import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { client } from "../api/generated/client.gen";
import { generateId, getCreatedItem, getTerminalCollection } from "./index";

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

describe("collection mutations", () => {
  const fetchMock = vi.fn<(request: Request) => Promise<Response>>();

  beforeEach(() => {
    client.setConfig({ baseUrl: "http://localhost/api", fetch: fetchMock as unknown as typeof fetch });
  });

  afterEach(() => {
    fetchMock.mockReset();
  });

  it("exposes the server side row of a created terminal", async () => {
    const created = { ...newTerminal(), id: 42 };
    fetchMock.mockImplementation(async (request) => jsonResponse(request.method === "POST" ? created : [created]));

    const transaction = getTerminalCollection(node_id).insert(newTerminal());
    await transaction.isPersisted.promise;

    expect(getCreatedItem(transaction)).toMatchObject({ id: 42 });
  });
});
