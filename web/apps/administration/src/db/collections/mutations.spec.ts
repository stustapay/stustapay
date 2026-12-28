import { toast } from "react-toastify";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { client } from "../api/generated/client.gen";
import { queryClient } from "./api";
import {
  generateId,
  getCreatedItem,
  getTerminalCollection,
  getTillCollection,
  getUserCollection,
  refetchNodeCollection,
} from "./index";

const node_id = 1;

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const newTerminal = () => ({
  id: generateId(),
  node_id,
  name: "terminal",
  description: "",
  till_id: null,
  session_uuid: null,
  registration_uuid: null,
  last_seen: "2026-01-01T00:00:00Z",
});

const user = {
  id: 7,
  node_id,
  login: "user",
  display_name: "User",
  description: null,
  user_tag_id: null,
  user_tag_uid: null,
  user_tag_uid_hex: null,
  user_tag_pin: null,
  transport_account_id: null,
  cash_register_id: null,
  cash_drawer_balance: null,
  terminal_ids: [],
};

describe("collection mutations", () => {
  const fetchMock = vi.fn<(request: Request) => Promise<Response>>();

  beforeEach(() => {
    client.setConfig({ baseUrl: "http://localhost/api", fetch: fetchMock as unknown as typeof fetch });
    vi.spyOn(toast, "error").mockReturnValue("toast");
  });

  afterEach(() => {
    vi.restoreAllMocks();
    fetchMock.mockReset();
  });

  it("exposes the server side row of a created terminal", async () => {
    const created = { ...newTerminal(), id: 42 };
    fetchMock.mockImplementation(async (request) => jsonResponse(request.method === "POST" ? created : [created]));

    const transaction = getTerminalCollection(node_id).insert(newTerminal());
    await transaction.isPersisted.promise;

    expect(getCreatedItem(transaction)).toMatchObject({ id: 42 });
  });

  it("rejects, rolls back and reports a mutation refused by the api", async () => {
    fetchMock.mockImplementation(async (request) =>
      request.method === "POST"
        ? jsonResponse({ type: "service", id: "InvalidArgument", message: "no pin was provided" }, 400)
        : jsonResponse([user])
    );
    const collection = getUserCollection(node_id);
    await collection.preload();

    const transaction = collection.update(user.id, (draft) => {
      draft.user_tag_uid_hex = "04A1B2C3D4E5F6";
    });

    await expect(transaction.isPersisted.promise).rejects.toThrow("400: no pin was provided");
    expect(collection.get(user.id)?.user_tag_uid_hex).toBeNull();
    expect(toast.error).toHaveBeenCalledExactlyOnceWith("400: no pin was provided");
  });
});

describe("till collection refresh", () => {
  it("keeps the tills and reports the error if a refresh fails", async () => {
    const till = { id: 3, node_id, name: "till", description: null, active_profile_id: 1, z_nr: 1, session_uuid: null };
    const fetchMock = vi.fn<(request: Request) => Promise<Response>>(async () => jsonResponse([till]));
    client.setConfig({ baseUrl: "http://localhost/api", fetch: fetchMock as unknown as typeof fetch });
    queryClient.setDefaultOptions({ queries: { retry: false } });
    const toastError = vi.spyOn(toast, "error").mockReturnValue("toast");
    vi.spyOn(console, "error").mockReturnValue();
    const collection = getTillCollection(node_id);
    const subscription = collection.subscribeChanges(() => undefined);
    await collection.preload();
    expect(collection.size).toBe(1);

    fetchMock.mockImplementation(async () => jsonResponse({ message: "bad gateway" }, 502));
    await refetchNodeCollection(node_id, "tills");

    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(collection.size).toBe(1);
    expect(toastError).toHaveBeenCalledOnce();
    subscription.unsubscribe();
    vi.restoreAllMocks();
  });
});
