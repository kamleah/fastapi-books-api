"use client";

/**
 * useResource: loads a list from the API and exposes create / update / remove.
 *
 * A 'hook' is a reusable function that holds React state. This one is the data layer
 * for the Books and Authors pages: it fetches one page of records, keeps loading/error
 * state, and re-fetches after every change.
 */

import { useCallback, useEffect, useState } from "react";
import { request } from "@/lib/api";

/**
 * Accept both legacy FastAPI list responses and paginated envelopes such as
 * { items: [...], total: 42, page: 1, page_size: 10 }.
 */
// The backend returns {items, total, page, ...}. This accepts that shape (and a plain
// array) and always returns the same structure for the UI.
function normalizeListResponse(payload, requestedPage, requestedPageSize) {
  if (Array.isArray(payload)) {
    // Older backend versions return every row as a plain array. The UI keeps
    // client-side pagination for this response shape while still sending the
    // standard page/page_size query parameters to the API.
    return {
      records: payload,
      total: payload.length,
      page: requestedPage,
      pageSize: requestedPageSize,
      serverPaginated: false,
    };
  }

  if (payload && typeof payload === "object") {
    const records = payload.items ?? payload.results ?? payload.data ?? payload.records;
    if (Array.isArray(records)) {
      const page = Number(payload.page ?? payload.current_page ?? requestedPage) || requestedPage;
      const pageSize = Number(payload.page_size ?? payload.per_page ?? requestedPageSize) || requestedPageSize;
      const total = Number(payload.total ?? payload.total_count ?? payload.count ?? records.length);
      return {
        records,
        total: Number.isFinite(total) ? total : records.length,
        page,
        pageSize,
        serverPaginated: true,
      };
    }
  }

  throw new Error("Unexpected list response. Expected an array or a paginated response with items and total.");
}

// Builds ?page=..&page_size=.. and calls the API.
async function fetchList(endpoint, page, pageSize, signal) {
  const url = new URL(endpoint, typeof window === "undefined" ? "http://localhost" : window.location.origin);
  url.searchParams.set("page", String(page));
  url.searchParams.set("page_size", String(pageSize));
  const data = await request(`${url.pathname}${url.search}`, { signal });
  return normalizeListResponse(data, page, pageSize);
}

/** CRUD state for one resource endpoint. Page and page_size are sent on every list fetch. */
// `endpoint` = null disables fetching (used when a page does not need the list).
export function useResource(endpoint, page = 1, pageSize = 10) {
  const [records, setRecords] = useState([]);
  const [total, setTotal] = useState(0);
  const [serverPaginated, setServerPaginated] = useState(false);
  const [loading, setLoading] = useState(Boolean(endpoint));
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async (signal) => {
    const result = await fetchList(endpoint, page, pageSize, signal);
    setRecords(result.records);
    setTotal(result.total);
    setServerPaginated(result.serverPaginated);
    setError("");
    return result;
  }, [endpoint, page, pageSize]);

  useEffect(() => {
    if (!endpoint) {
      setRecords([]);
      setTotal(0);
      setLoading(false);
      return undefined;
    }
    // If page/pageSize changes while a request is still running, the cleanup below
    // aborts the old request so a slow response cannot overwrite newer data.
    const controller = new AbortController();
    setLoading(true);
    load(controller.signal)
      .catch((caught) => {
        if (caught?.name !== "AbortError") setError(caught.message || "Could not load records.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [endpoint, load]);

  const reload = useCallback(async () => {
    if (!endpoint) return;
    setRefreshing(true);
    try {
      await load();
    } catch (caught) {
      setError(caught.message || "Could not load records.");
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  }, [endpoint, load]);

  // Mutations throw on failure so forms can show a useful error to the user.
  // Mutations reload the list afterwards, so the table always shows the server's truth.
  const create = useCallback(async (payload) => {
    await request(endpoint, { method: "POST", body: payload });
    await reload();
  }, [endpoint, reload]);

  const update = useCallback(async (id, payload) => {
    await request(`${endpoint}/${id}`, { method: "PATCH", body: payload });
    await reload();
  }, [endpoint, reload]);

  const remove = useCallback(async (id) => {
    await request(`${endpoint}/${id}`, { method: "DELETE" });
    await reload();
  }, [endpoint, reload]);

  return { records, total, serverPaginated, loading, refreshing, error, reload, create, update, remove };
}
