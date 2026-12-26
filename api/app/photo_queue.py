"""Works through added photos in the background, one at a time.

Everything it has to do is in the database, so it carries on after a restart.
Try-on pictures come first, because someone is waiting for them. Then photos are
read, so that new clothes can be used soon. Their shop-style pictures follow.
When Cloudflare's free allowance is used up, the queue waits for the next day.
"""

import logging
import math
from datetime import UTC, datetime, time, timedelta
from threading import Event, Thread

from sqlalchemy import ColumnElement, func, or_, select, update
from sqlalchemy.orm import Session

from app import cloudflare
from app.batch_message import tell_when_ready
from app.cutout import UnreadablePhoto, open_photo, to_webp
from app.models import Batch, Item, TryOn, Upload
from app.photos import PhotoStore, photo_store
from app.pieces import Finder, find_pieces
from app.shop_picture import make_shop_picture
from app.storage import engine
from app.try_on_picture import make_try_on

log = logging.getLogger(__name__)

type Job = TryOn | Upload | Item
# In this order, because someone is waiting for a try-on picture.
JOBS = (TryOn, Upload, Item)

MOST_ATTEMPTS = 3
# After this long, whoever started a job has stopped, and it is free again.
LONGEST_JOB = timedelta(minutes=10)
RETRY_AFTER = timedelta(minutes=2)
# If a browser is closed before it has sent every photo, the ones that arrived
# count as the whole batch after this long.
LONGEST_UPLOAD = timedelta(hours=1)

# For the estimate: how long each step takes on a free server, and how many
# pictures Cloudflare makes for free in a day.
READ_SECONDS, PICTURE_SECONDS = 40, 40
PICTURES_A_DAY = 65


class PhotoQueue:
    def __init__(self) -> None:
        self.paused_until: datetime | None = None
        self._new_work = Event()

    @property
    def is_paused(self) -> bool:
        return self.paused_until is not None and datetime.now(UTC) < self.paused_until

    def start(self) -> None:
        Thread(target=self._run, name="photo-queue", daemon=True).start()

    def wake(self) -> None:
        self._new_work.set()

    def _run(self) -> None:
        photos, find = photo_store(), Finder()
        while True:
            self._new_work.clear()
            try:
                with Session(engine()) as session:
                    while self.work_once(session, photos, find):
                        finish_batches(session)
                    finish_batches(session)
                    wait = self._seconds_to_wait(session)
            except Exception:
                # The queue has to survive whatever goes wrong with one photo.
                log.exception("The photo queue will try again.")
                wait = RETRY_AFTER.total_seconds()
            self._new_work.wait(wait)

    def work_once(self, session: Session, photos: PhotoStore, find: Finder) -> bool:
        """Do the next job. Returns False when there is none for now."""
        now = datetime.now(UTC)
        if self.is_paused:
            return False
        self.paused_until = None
        job = next(filter(None, (_claim(kind, session, now) for kind in JOBS)), None)
        if job is None:
            return False
        kind, job_id = type(job), job.id
        try:
            if isinstance(job, Upload):
                _read(job, session, photos, find)
            elif isinstance(job, TryOn):
                make_try_on(job, session, photos, find)
                job.is_due = False
                job.busy_until = None
            else:
                make_shop_picture(job, photos, find)
                job.picture_due = False
                job.busy_until = None
            session.commit()
        except cloudflare.AllowanceUsed:
            session.rollback()
            self.paused_until = _next_midnight(now)
            _put_back(job, session)
            return False
        except Exception as error:
            session.rollback()
            if session.get(kind, job_id) is None:
                # It was deleted in the meantime, so its new picture goes too.
                photos.delete([job_id])
                return True
            log.warning("A photo job failed: %r", error)
            _fail(job, error, session)
        return True

    def next_work(self, session: Session) -> datetime | None:
        """Return when there is something to do, if there is."""
        times = [
            job.busy_until or datetime.now(UTC)
            for kind in JOBS
            for job in session.scalars(select(kind).where(_is_waiting(kind)))
        ]
        if not times:
            return None
        return max(min(times), self.paused_until or min(times))

    def _seconds_to_wait(self, session: Session) -> float | None:
        next_work = self.next_work(session)
        if next_work is None:
            open_batches = select(Batch.id).where(Batch.finished_at.is_(None))
            is_open = session.scalars(open_batches).first() is not None
            return LONGEST_UPLOAD.total_seconds() if is_open else None
        return max(1, (next_work - datetime.now(UTC)).total_seconds())

    def ready_at(self, session: Session) -> datetime:
        """Estimate when all waiting photos of everyone are done."""
        now = datetime.now(UTC)
        waiting = {
            kind: session.scalar(
                select(func.count()).select_from(kind).where(_is_waiting(kind))
            )
            for kind in JOBS
        }
        reads, pictures = waiting[Upload], sum(waiting.values())
        midnight = _next_midnight(now)
        if self.is_paused:
            left_today = 0
        else:
            today = midnight - timedelta(days=1)
            made_today = sum(
                session.scalar(select(func.count()).where(made_at >= today))
                for made_at in (Item.redrawn_at, TryOn.made_at)
            )
            left_today = max(0, PICTURES_A_DAY - made_today)
        if pictures <= left_today:
            seconds = reads * READ_SECONDS + pictures * PICTURE_SECONDS
            return now + timedelta(seconds=seconds)
        pictures -= left_today
        full_days = math.ceil(pictures / PICTURES_A_DAY) - 1
        on_last_day = pictures - full_days * PICTURES_A_DAY
        return midnight + timedelta(
            days=full_days, seconds=on_last_day * PICTURE_SECONDS
        )


queue = PhotoQueue()


def _is_waiting(kind: type[Job]) -> ColumnElement[bool]:
    if kind is Upload:
        return Upload.failure == ""
    return (TryOn.is_due if kind is TryOn else Item.picture_due).is_(True)


def _claim(kind: type[Job], session: Session, now: datetime) -> Job | None:
    """Take the oldest job, unless another copy of the app was faster."""
    is_free = or_(kind.busy_until.is_(None), kind.busy_until < now)
    attempts = Item.picture_attempts if kind is Item else kind.attempts
    while True:
        job = session.scalars(
            select(kind).where(_is_waiting(kind), is_free).order_by(kind.created_at)
        ).first()
        if job is None:
            return None
        claimed = session.execute(
            update(kind)
            .where(kind.id == job.id, _is_waiting(kind), is_free)
            .values({attempts: attempts + 1, kind.busy_until: now + LONGEST_JOB})
        )
        session.commit()
        if claimed.rowcount == 1:
            return job


def _read(upload: Upload, session: Session, photos: PhotoStore, find: Finder) -> None:
    batch = session.get_one(Batch, upload.batch_id)
    original = open_photo(photos.read(upload.id, "original"))
    pieces = find_pieces(
        original,
        find,
        batch.parts,
        # The owner can describe the clothes if the reader keeps failing.
        use_reader=upload.attempts < MOST_ATTEMPTS,
    )
    for piece in pieces:
        item = piece.item
        item.owner_id, item.batch_id = upload.owner_id, batch.id
        session.add(item)
        session.flush()
        photos.save(item.id, "original", to_webp(original))
        photos.save(item.id, "cutout", to_webp(piece.cutout))
    if pieces:
        photos.delete([upload.id])
        session.delete(upload)
    else:
        upload.failure = "The clothes you chose were not found in this photo."


def _put_back(job: Job, session: Session) -> None:
    """Free a job that could not be tried today."""
    job.busy_until = None
    if isinstance(job, Item):
        job.picture_attempts -= 1
    else:
        job.attempts -= 1
    session.commit()


def _fail(job: Job, error: Exception, session: Session) -> None:
    job.busy_until = datetime.now(UTC) + RETRY_AFTER
    if isinstance(job, Upload):
        if isinstance(error, UnreadablePhoto):
            job.failure = str(error)
        elif job.attempts >= MOST_ATTEMPTS:
            job.failure = "This photo could not be read."
    elif isinstance(job, TryOn):
        if job.attempts >= MOST_ATTEMPTS:
            job.is_due = False
            job.busy_until = None
            job.failure = "This picture could not be made."
    elif job.picture_attempts >= MOST_ATTEMPTS:
        # The item keeps its cutout, and its owner can ask for a picture again.
        job.picture_due = False
        job.needs_check = True
        job.busy_until = None
    session.commit()


def finish_batches(session: Session) -> None:
    """Tell people whose photos have all been worked through."""
    batches = session.scalars(select(Batch).where(Batch.finished_at.is_(None))).all()
    for batch in batches:
        is_sent = batch.is_complete or (
            batch.created_at < datetime.now(UTC) - LONGEST_UPLOAD
        )
        if not is_sent or _has_work(batch, session):
            continue
        batch.finished_at = datetime.now(UTC)
        session.commit()
        if batch.photo_count:
            tell_when_ready(batch, session)


def _has_work(batch: Batch, session: Session) -> bool:
    return any(
        session.scalars(
            select(kind.id).where(kind.batch_id == batch.id, _is_waiting(kind))
        ).first()
        for kind in (Upload, Item)
    )


def _next_midnight(now: datetime) -> datetime:
    return datetime.combine(now.date() + timedelta(days=1), time(0, 1), UTC)
