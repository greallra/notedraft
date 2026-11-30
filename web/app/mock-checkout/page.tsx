import Link from "next/link";
import { PACKS } from "@/lib/payments";
import { readCheckoutSession } from "@/lib/payments/mock";
import { getOrCreateUser } from "@/lib/user";
import { payMock } from "./actions";

// The mock's stand-in for Stripe's hosted checkout page. With PAYMENTS=stripe nothing links here.
export default async function MockCheckoutPage({ searchParams }: PageProps<"/mock-checkout">) {
  const user = await getOrCreateUser();
  const { session: token } = await searchParams;
  const session = typeof token === "string" ? readCheckoutSession(token) : null;

  if (!session || session.userId !== user.id) {
    return (
      <div className="mx-auto w-full max-w-md px-6 py-16 text-center">
        <h1 className="text-xl font-semibold">This checkout link isn&apos;t valid</h1>
        <p className="mt-2 text-sm text-muted">It may have expired or been changed.</p>
        <Link href="/billing" className="mt-6 inline-block text-sm font-medium text-brand-text hover:underline">
          Back to billing
        </Link>
      </div>
    );
  }

  const pack = PACKS[session.pack];
  return (
    <div className="mx-auto w-full max-w-md px-6 py-12">
      <p className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-2 text-center text-xs text-amber-200">
        <span className="font-semibold">Demo:</span> no real payment. No card is charged.
      </p>

      <div className="mt-6 rounded-xl border border-line bg-surface p-6">
        <p className="text-sm text-muted">Pay NoteDraft</p>
        <p className="mt-1 text-3xl font-semibold tracking-tight">{pack.price}</p>

        <dl className="mt-6 divide-y divide-line border-y border-line text-sm">
          <div className="flex justify-between py-3">
            <dt className="text-muted">{pack.label}</dt>
            <dd>{pack.price}</dd>
          </div>
          <div className="flex justify-between py-3 font-medium">
            <dt>Total</dt>
            <dd>{pack.price}</dd>
          </div>
        </dl>

        <div className="mt-6 rounded-lg border border-line bg-raised px-3 py-2.5 font-mono text-sm text-muted">
          4242 4242 4242 4242 · 12/34 · 123
        </div>

        {/* bind() bakes the session token into the action, so the form needs no hidden input. */}
        <form action={payMock.bind(null, token as string)} className="mt-6">
          <button
            type="submit"
            className="w-full rounded-lg bg-brand px-4 py-2.5 font-medium text-white shadow-lg shadow-brand/25 hover:bg-brand-hover"
          >
            Pay (test) {pack.price}
          </button>
        </form>
        <Link
          href="/billing?canceled=1"
          className="mt-3 block text-center text-sm text-muted hover:text-fg"
        >
          Cancel
        </Link>
      </div>
    </div>
  );
}
