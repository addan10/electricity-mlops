import { NextResponse, type NextRequest } from "next/server";

/**
 * Soft auth gate.
 *
 * The access_token cookie is httpOnly, so we only check its presence,
 * not its validity. The backend is the real source of truth: a bad or
 * expired token still produces a 401 at the API, which the AuthProvider
 * catches and clears locally.
 */

const PROTECTED_PREFIXES = ["/dashboard", "/historical", "/forecast", "/admin"];
const AUTH_PAGES = ["/login", "/register"];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const token = request.cookies.get("access_token");

  const isProtected = PROTECTED_PREFIXES.some(
    (p) => pathname === p || pathname.startsWith(p + "/"),
  );
  const isAuthPage = AUTH_PAGES.includes(pathname);

  if (isProtected && !token) {
    const url = new URL("/login", request.url);
    url.searchParams.set("next", pathname);
    return NextResponse.redirect(url);
  }

  if (isAuthPage && token) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/historical/:path*",
    "/forecast/:path*",
    "/admin/:path*",
    "/login",
    "/register",
  ],
};