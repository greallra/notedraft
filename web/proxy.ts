import { clerkMiddleware } from "@clerk/nextjs/server";

// Makes the Clerk session available to auth() on the server. It does NOT protect any page: each protected page,
// server action and route handler calls `await auth.protect()` itself, as Clerk recommends, because URL matching here
// can drift from how Next.js actually routes requests.
export default clerkMiddleware();

export const config = {
  matcher: [
    // Everything except Next.js internals and static files
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest|mp4|webm)).*)",
    "/(api|trpc)(.*)",
  ],
};
