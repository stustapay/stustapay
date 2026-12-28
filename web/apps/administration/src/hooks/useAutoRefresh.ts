import * as React from "react";

/** Periodically call `refresh` while the page is visible. */
export const useAutoRefresh = (refresh: () => void, intervalMs: number) => {
  React.useEffect(() => {
    const interval = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        refresh();
      }
    }, intervalMs);
    return () => window.clearInterval(interval);
  }, [refresh, intervalMs]);
};
