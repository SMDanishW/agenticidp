import { getToken } from "@/lib/auth";
import type { WsEvent } from "@/lib/types";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

export function openJobSocket(
  jobId: string,
  onEvent: (event: WsEvent) => void,
  onClose?: () => void
): WebSocket {
  const token = getToken();
  const url = `${WS_URL}/api/v1/jobs/${jobId}/ws${token ? `?token=${token}` : ""}`;
  const ws = new WebSocket(url);

  ws.onmessage = (e) => {
    try {
      onEvent(JSON.parse(e.data) as WsEvent);
    } catch {
      // ignore malformed frames
    }
  };

  ws.onclose = () => onClose?.();
  ws.onerror = () => ws.close();

  return ws;
}
