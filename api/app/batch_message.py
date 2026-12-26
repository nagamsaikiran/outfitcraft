"""Tells people that all the photos they added together are done."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import brevo, push
from app.auth import website
from app.email_layout import email_page
from app.models import Batch, Device, Item, Member, Upload


def tell_when_ready(batch: Batch, session: Session) -> None:
    new, to_check = (
        session.scalar(
            select(func.count())
            .select_from(Item)
            .where(Item.batch_id == batch.id, *only)
        )
        for only in ((), (Item.needs_check,))
    )
    failed = session.scalar(
        select(func.count()).select_from(Upload).where(Upload.batch_id == batch.id)
    )
    title = "Your clothes are ready"
    text = f"{_count(new, 'new item')} from {_count(batch.photo_count, 'photo')}."
    if to_check:
        text += f" Please check {_count(to_check, 'item')}."
    if failed:
        text += f" {_count(failed, 'photo')} could not be used."

    if batch.tell_by_phone:
        devices = session.scalars(
            select(Device).where(Device.owner_id == batch.owner_id)
        ).all()
        push.notify_all(
            devices,
            session,
            title=title,
            body=text,
            address="/wardrobe/add",
            tag="photos-ready",
        )
        session.commit()
    member = session.get(Member, batch.owner_id)
    if batch.tell_by_email and member:
        address = f"{website()}/wardrobe/add"
        html = email_page(
            title,
            text,
            ("See your new clothes", address),
            footer="You asked for this email when you added the photos.",
            footer_link=("Open your wardrobe", f"{website()}/wardrobe"),
        )
        try:
            brevo.send_email(member.email, title, html, f"{text}\n\n{address}\n")
        except brevo.EmailNotSent:
            # The app shows the same when they open it.
            return


def _count(number: int, thing: str) -> str:
    return f"{number} {thing}" if number == 1 else f"{number} {thing}s"
