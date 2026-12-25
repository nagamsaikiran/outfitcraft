"use client";

import { useState } from "react";
import useSWR from "swr";
import { Field } from "@/components/field";
import { PEOPLE_URL, type Person } from "@/lib/account";
import { deleteRecord, fetchJson, sendJson } from "@/lib/api";

/** Lets the owner invite people and remove them. */
export function People({ ownEmail }: { ownEmail: string }) {
  const { data: people = [], mutate } = useSWR<Person[]>(PEOPLE_URL, fetchJson);
  const [email, setEmail] = useState("");
  const [removing, setRemoving] = useState<string>();
  const [status, setStatus] = useState<string>();

  async function run(action: () => Promise<unknown>, done: string) {
    setStatus(undefined);
    try {
      await action();
      setStatus(done);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Please try again.");
    }
    await mutate();
  }

  async function invite() {
    await run(async () => {
      await sendJson("POST", PEOPLE_URL, { email });
      setEmail("");
    }, `Invitation sent to ${email}.`);
  }

  async function remove(person: Person) {
    setRemoving(undefined);
    await run(
      () => deleteRecord(`${PEOPLE_URL}/${encodeURIComponent(person.email)}`),
      person.has_joined ? "Account deleted." : "Invitation cancelled.",
    );
  }

  return (
    <Field
      label="People"
      value={people.length === 1 ? "Only you" : `${people.length}`}
      help="Everyone has their own wardrobe. Nobody sees anyone else's, you included."
    >
      <form
        className="flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          void invite();
        }}
      >
        <input
          type="email"
          aria-label="Email address to invite"
          placeholder="Email address"
          autoComplete="off"
          maxLength={254}
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          className="min-w-0 flex-1 rounded-md border border-line bg-tile px-3 py-2"
        />
        <button
          type="submit"
          className="rounded-md bg-ink px-4 py-2 text-sm font-medium text-page"
        >
          Invite
        </button>
      </form>
      {status && (
        <p role="status" className="mt-3 text-sm text-muted">
          {status}
        </p>
      )}
      <ul className="mt-3 divide-y divide-line text-sm">
        {people.map((person) => (
          <li key={person.email} className="py-2.5">
            <div className="flex items-baseline gap-3">
              <span className="min-w-0 grow truncate">{person.email}</span>
              {!person.has_joined && (
                <span className="text-muted">Invited</span>
              )}
              {person.email === ownEmail ? (
                <span className="text-muted">You</span>
              ) : (
                removing !== person.email && (
                  <button
                    type="button"
                    aria-label={`${person.has_joined ? "Remove" : "Cancel invitation for"} ${person.email}`}
                    onClick={() =>
                      person.has_joined
                        ? setRemoving(person.email)
                        : void remove(person)
                    }
                    className="underline"
                  >
                    {person.has_joined ? "Remove" : "Cancel"}
                  </button>
                )
              )}
            </div>
            {removing === person.email && (
              <div className="mt-2">
                <p className="text-muted">
                  This deletes their account, clothes and photos.
                </p>
                <div className="mt-2 flex gap-5">
                  <button
                    type="button"
                    onClick={() => void remove(person)}
                    className="font-medium text-alert underline"
                  >
                    Delete for good
                  </button>
                  <button type="button" onClick={() => setRemoving(undefined)}>
                    Keep
                  </button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
    </Field>
  );
}
