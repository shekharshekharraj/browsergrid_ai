import { create } from "zustand";

interface QueueDepthPoint {
  time: string;
  depth: number;
}

interface AppState {
  systemOnline: boolean;
  queueDepth: number;
  queueDepthHistory: QueueDepthPoint[];
  setSystemOnline: (online: boolean) => void;
  setQueueDepth: (depth: number) => void;
  appendQueueDepth: (depth: number) => void;
  clearQueueDepthHistory: () => void;
}

export const useAppStore = create<AppState>((set) => ({
  systemOnline: false,
  queueDepth: 0,
  queueDepthHistory: [],
  setSystemOnline: (online) => set({ systemOnline: online }),
  setQueueDepth: (depth) => set({ queueDepth: depth }),
  appendQueueDepth: (depth) =>
    set((state) => {
      const time = new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      });
      const next = [...state.queueDepthHistory, { time, depth }];
      return {
        queueDepth: depth,
        queueDepthHistory: next.slice(-24),
      };
    }),
  clearQueueDepthHistory: () => set({ queueDepthHistory: [] }),
}));
