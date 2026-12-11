import { auth } from "@/lib/auth";

export const maxDuration = 120;

const DECISION_PATH = /^decisions\/decision-[a-f0-9]{32}$/;
const ACTION_PATH = /^decisions\/decision-[a-f0-9]{32}\/(route|run-local|postpone)$/;
const AUDIT_PATH = /^decisions\/decision-[a-f0-9]{32}\/audit\.csv$/;
const PRIVATE_HEADERS = { "Cache-Control": "private, no-store" };

function failure(status: number, detail: string) {
  return Response.json({ detail }, { status, headers: PRIVATE_HEADERS });
}

async function forward(
  request: Request,
  { params }: { params: Promise<{ path: string[] }> }
) {
  const path = (await params).path.join("/");
  const start = request.method === "POST" && path === "decisions/start";
  const action = request.method === "POST" && ACTION_PATH.test(path);
  const read = request.method === "GET" && (DECISION_PATH.test(path) || AUDIT_PATH.test(path));
  if (!start && !action && !read) {
    return failure(404, "Advisor endpoint not found.");
  }

  const session = await auth();
  const ownerId = session?.user?.id;
  if (!ownerId) {
    return failure(401, "Sign in again to continue.");
  }

  let body: string | undefined;
  if (start || action) {
    const host = request.headers.get("host");
    const scheme = request.headers.get("x-forwarded-proto") ?? new URL(request.url).protocol.slice(0, -1);
    if (!host || request.headers.get("origin") !== `${scheme}://${host}`) {
      return failure(403, "This action must come from the Advisor dashboard.");
    }

    try {
      const input = await request.text();
      if (input.length > 4096) {
        return failure(413, "The decision request is too large.");
      }
      const payload = JSON.parse(input);
      if (!payload || Array.isArray(payload) || typeof payload !== "object") {
        return failure(400, "Invalid decision request.");
      }
      body = JSON.stringify(start ? payload : {
        manager_id: session.user.email?.trim().slice(0, 120) || ownerId,
        override_reason: payload.override_reason,
      });
    } catch {
      return failure(400, "Invalid decision request.");
    }
  }

  const base = process.env.BACKEND_API_BASE_URL?.replace(/\/+$/, "");
  const secret = process.env.ADVISOR_API_SECRET;
  if (!base || !secret) {
    return failure(503, "The decision service is being configured.");
  }

  try {
    const upstream = await fetch(`${base}/${path}`, {
      method: request.method,
      headers: {
        Authorization: `Bearer ${secret}`,
        "X-Advisor-Owner": ownerId,
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(105_000),
    });
    if (upstream.status >= 500) {
      const detail = await upstream.json().catch(() => null);
      return failure(503, typeof detail?.detail === "string" && upstream.status === 503
        ? detail.detail
        : "The decision service is temporarily unavailable. Please try again.");
    }
    if (upstream.status === 401) {
      return failure(503, "The decision service is being configured.");
    }

    const headers = new Headers(PRIVATE_HEADERS);
    for (const header of ["Content-Type", "Content-Disposition"]) {
      const value = upstream.headers.get(header);
      if (value) headers.set(header, value);
    }
    return new Response(upstream.body, { status: upstream.status, headers });
  } catch {
    return failure(503, "The decision service is slow to respond. Please try again.");
  }
}

export { forward as GET, forward as POST };
