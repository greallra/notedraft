import { getOrCreateUser } from "@/lib/user";
import { NoteForm } from "./note-form";

// getOrCreateUser() calls auth.protect(), so signed-out visitors are sent to sign-in before anything else runs.
// First visit creates the user's row with 5 credits.
export default async function NotesPage() {
  const user = await getOrCreateUser();

  return (
    <div className="mx-auto w-full max-w-6xl px-6 py-10">
      <h1 className="text-2xl font-semibold tracking-tight">Draft a session note</h1>
      <p className="mt-2 max-w-2xl text-sm text-muted">
        The client&apos;s name, dates, phone numbers and emails are masked before anything is sent to the AI.
        Only the masked version is saved.
      </p>
      <div className="mt-8">
        <NoteForm credits={user.credits} />
      </div>
    </div>
  );
}
