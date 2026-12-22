const UPSTREAM = "https://MazingService.eu.pythonanywhere.com";

export default {
  async fetch(request) {
    const incoming = new URL(request.url);

    if (incoming.pathname === "/") {
      return new Response(
        "<!doctype html><html lang=\"ru\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>MazingVPN Mirror</title><body style=\"margin:0;background:#0e1116;color:#e8eef5;font:16px Arial;display:grid;place-items:center;min-height:100vh\"><main style=\"background:#161b22;padding:28px;border-radius:18px;text-align:center\"><h2 style=\"color:#4fd1c5\">MazingVPN</h2><p>Зеркало доступно</p></main></body></html>",
        { headers: { "content-type": "text/html; charset=utf-8" } }
      );
    }

    if (incoming.pathname === "/health") {
      return new Response("OK", { headers: { "content-type": "text/plain; charset=utf-8" } });
    }

    if (incoming.pathname === "/__upstream_check") {
      try {
        const response = await fetch(UPSTREAM, {
          method: "GET",
          redirect: "manual",
          headers: { "user-agent": "MazingVPN-Mirror-Probe/1.0" }
        });
        return Response.json({
          reachable: true,
          upstream_status: response.status,
          upstream_status_text: response.statusText
        });
      } catch (error) {
        return Response.json({
          reachable: false,
          error: String(error)
        }, { status: 502 });
      }
    }

    if (!incoming.pathname.startsWith("/sub/")) {
      return new Response("Not Found", { status: 404 });
    }

    const upstreamUrl = new URL(UPSTREAM);
    upstreamUrl.pathname = incoming.pathname;
    upstreamUrl.search = incoming.search;

    const headers = new Headers(request.headers);
    headers.delete("host");
    headers.delete("content-length");

    try {
      const upstreamResponse = await fetch(upstreamUrl.toString(), {
        method: request.method,
        headers,
        redirect: "manual"
      });

      const responseHeaders = new Headers(upstreamResponse.headers);
      responseHeaders.delete("content-encoding");
      responseHeaders.delete("content-length");
      responseHeaders.set("cache-control", "no-store");

      return new Response(upstreamResponse.body, {
        status: upstreamResponse.status,
        statusText: upstreamResponse.statusText,
        headers: responseHeaders
      });
    } catch (error) {
      return new Response("Upstream connection failed: " + String(error), {
        status: 502,
        headers: { "content-type": "text/plain; charset=utf-8" }
      });
    }
  }
};
