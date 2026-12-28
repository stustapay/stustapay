import type { InvalidateOptions } from "@tanstack/query-core";
import * as React from "react";

import type { PaginatedListOrder, PaginatedListTransaction } from "../api/generated";
import { queryClient } from "./api";

export const commonQueryCollectionOptions = {
  refetchOnMount: "always",
  refetchOnWindowFocus: true,
  refetchOnReconnect: true,
} as const;

export const DEFAULT_PAGE_SIZE = 100;

let lastId = 1_000_000_000;

export const generateId = () => {
  lastId++;
  return lastId;
};

// Rows are inserted with a temporary id from generateId(). Insert handlers record the row returned by the
// server here, so that callers waiting for the transaction can get at the real id.
export const setCreatedItem = (transaction: { metadata: Record<string, unknown> }, item: unknown) => {
  transaction.metadata.createdItem = item;
};

export const getCreatedItem = (transaction: { metadata: Record<string, unknown> }) => transaction.metadata.createdItem;

export const refetchNodeCollection = (nodeId: number, resource: string, options?: InvalidateOptions) =>
  queryClient.invalidateQueries({ queryKey: ["nodes", nodeId, resource] }, options);

export const refetchTillTerminalCollections = (nodeId: number) =>
  Promise.all([refetchNodeCollection(nodeId, "tills"), refetchNodeCollection(nodeId, "terminals")]);

export const usePaginatedQueryTotal = (nodeId: number, resource: "orders" | "transactions") => {
  const readTotal = React.useCallback(() => {
    const queries = queryClient.getQueryCache().findAll({ queryKey: ["nodes", nodeId, resource] });
    for (const query of [...queries].toReversed()) {
      const data = query.state.data as PaginatedListOrder | PaginatedListTransaction | undefined;
      if (data && "total" in data) {
        return data.total;
      }
    }
    return 0;
  }, [nodeId, resource]);

  const [total, setTotal] = React.useState(readTotal);

  React.useEffect(() => {
    setTotal(readTotal());
    return queryClient.getQueryCache().subscribe(() => {
      setTotal(readTotal());
    });
  }, [readTotal]);

  return total;
};
