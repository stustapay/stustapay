import { QueryClient } from "@tanstack/query-core";
import { toast } from "react-toastify";
import { z } from "zod";

import { store } from "@/store";

import { client } from "../api/generated/client.gen";

client.interceptors.request.use((request) => {
  const token = store.getState().auth.token;
  if (token) {
    request.headers.set("Authorization", `Bearer ${token}`);
  }
  return request;
});

const ErrorSchema = z.object({ message: z.string() });

// By default the client resolves with an `error` field for failed requests, which would make collections treat
// rejected mutations as persisted. Throwing here makes them roll back the optimistic change instead.
client.interceptors.error.use((error, response, _request, options) => {
  if (options.method === "GET") {
    return error;
  }
  const parsed = ErrorSchema.safeParse(error);
  const reason = parsed.success ? parsed.data.message : response?.statusText || "request failed";
  const msg = response ? `${response.status}: ${reason}` : reason;
  toast.error(msg);
  throw new Error(msg, { cause: error });
});

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnMount: true,
      refetchOnReconnect: true,
      refetchOnWindowFocus: true,
    },
  },
});
