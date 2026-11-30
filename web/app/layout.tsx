import type { Metadata } from "next";
import Link from "next/link";
import { ClerkProvider, Show, SignInButton, SignUpButton, UserButton } from "@clerk/nextjs";
import { Geist, Geist_Mono } from "next/font/google";
import { clerkAppearance } from "./clerk-appearance";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "NoteDraft",
  description: "Rough ABA session notes into an insurance-ready clinical note.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">
        <ClerkProvider appearance={clerkAppearance}>
          <div className="border-b border-amber-500/20 bg-amber-500/10 px-4 py-2 text-center text-xs text-amber-200">
            <span className="font-semibold">Demo only.</span> NoteDraft is not HIPAA-compliant: use made-up data,
            never real patient information.
          </div>

          <header className="sticky top-0 z-10 border-b border-line bg-canvas/80 backdrop-blur">
            <div className="mx-auto flex h-14 w-full max-w-6xl items-center justify-between px-6">
              <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
                <span className="grid size-7 place-items-center rounded-md bg-brand text-sm text-white shadow-lg shadow-brand/30">
                  N
                </span>
                NoteDraft
              </Link>
              <nav className="flex items-center gap-3 text-sm">
                <Show when="signed-in">
                  <Link href="/notes" className="rounded-md px-3 py-1.5 font-medium text-muted hover:bg-raised hover:text-fg">
                    Notes
                  </Link>
                  <Link href="/billing" className="rounded-md px-3 py-1.5 font-medium text-muted hover:bg-raised hover:text-fg">
                    Billing
                  </Link>
                  <UserButton />
                </Show>
                <Show when="signed-out">
                  <SignInButton>
                    <button className="rounded-md px-3 py-1.5 font-medium text-muted hover:bg-raised hover:text-fg">
                      Sign in
                    </button>
                  </SignInButton>
                  <SignUpButton>
                    <button className="rounded-md bg-brand px-3 py-1.5 font-medium text-white hover:bg-brand-hover">
                      Sign up
                    </button>
                  </SignUpButton>
                </Show>
              </nav>
            </div>
          </header>

          <main className="flex flex-1 flex-col">{children}</main>
        </ClerkProvider>
      </body>
    </html>
  );
}
