import { PACKS } from "@/lib/payments";
import { getOrCreateUser } from "@/lib/user";
import { buyCredits } from "./actions";

const pack = PACKS.notes_20;

// getOrCreateUser() calls auth.protect(), so signed-out visitors go to sign-in first.
export default async function BillingPage({ searchParams }: PageProps<"/billing">) {
  const user = await getOrCreateUser();
  const { success, canceled } = await searchParams;

  return (
    <div className="mx-auto w-full max-w-2xl px-6 py-10">
      <h1 className="text-2xl font-semibold tracking-tight">Billing</h1>
      <p className="mt-2 text-sm text-muted">Each drafted note uses 1 credit.</p>

      {success && (
        <p role="status" className="mt-6 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200">
          Payment received: {pack.credits} credits added.
        </p>
      )}
      {canceled && (
        <p role="status" className="mt-6 rounded-lg border border-line bg-raised px-4 py-3 text-sm text-muted">
          Checkout canceled. You weren&apos;t charged.
        </p>
      )}

      <div className="mt-8 rounded-xl border border-line bg-surface p-6">
        <p className="text-sm text-muted">Balance</p>
        <p className="mt-1 text-4xl font-semibold tracking-tight">
          {user.credits} <span className="text-lg font-normal text-muted">{user.credits === 1 ? "credit" : "credits"}</span>
        </p>

        <form action={buyCredits} className="mt-6 flex items-center justify-between gap-4 border-t border-line pt-6">
          <div>
            <p className="font-medium">{pack.label}</p>
            <p className="text-sm text-muted">{pack.price} · one-time</p>
          </div>
          <button
            type="submit"
            className="rounded-lg bg-brand px-4 py-2 text-sm font-medium text-white shadow-lg shadow-brand/25 hover:bg-brand-hover"
          >
            Buy {pack.label} · {pack.price}
          </button>
        </form>
      </div>

      {/* The webhook test script needs this id (pnpm mock-webhook --user <id>). */}
      <p className="mt-6 text-xs text-muted">
        Account id: <code className="font-mono">{user.id}</code>
      </p>
    </div>
  );
}
