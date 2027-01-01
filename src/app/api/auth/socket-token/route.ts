import { AUTH_COOKIE_NAME, getCookieValue } from "@/lib/auth/backend-auth";
import { NextResponse } from "next/server";

export async function GET(request: Request) {
  const token = getCookieValue(request.headers.get("cookie"), AUTH_COOKIE_NAME);

  if (!token) {
    return NextResponse.json({ message: "Belum login" }, { status: 401 });
  }

  return NextResponse.json({ token });
}
