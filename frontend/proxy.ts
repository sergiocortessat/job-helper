import createMiddleware from "next-intl/middleware";
import { routing } from "@/lib/i18n/routing";

export default createMiddleware(routing);

export const config = {
  // Every path except Next.js internals and files (the ones with a dot).
  matcher: "/((?!api|trpc|_next|_vercel|.*\\..*).*)",
};
