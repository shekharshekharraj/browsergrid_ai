import { useEffect, useRef } from "react";
import { getWebSocketUrl } from "../api/client";
import type { LogEntry } from "../types/log";

export function useWebSocket(
  path: string,
  onMessage: (entry: LogEntry) => void,
  enabled = true,
) {
  const onMessageRef = useRef(onMessage);
  onMessageRef.current = onMessage;

  useEffect(() => {
    if (!enabled) {
      return;
    }

    const socket = new WebSocket(getWebSocketUrl(path));

    socket.onmessage = (event) => {
      try {
        const entry = JSON.parse(event.data) as LogEntry;
        onMessageRef.current(entry);
      } catch {
        // ignore malformed messages
      }
    };

    const keepAlive = window.setInterval(() => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send("ping");
      }
    }, 30000);

    return () => {
      window.clearInterval(keepAlive);
      socket.close();
    };
  }, [path, enabled]);
}
