import { apiRequest } from "./client";
import type {
  GetTheatresParams,
  PaginatedTheatresResponse,
  Theatre,
} from "../types/theatre";

interface RawPaginatedResponse {
  items?: Theatre[];
  theatres?: Theatre[];
  data?: Theatre[];
  total?: number;
  page?: number;
  limit?: number;
  total_pages?: number;
  totalPages?: number;
}

export async function getTheatres(
  params: GetTheatresParams,
): Promise<PaginatedTheatresResponse> {
  const query = new URLSearchParams();
  const trimmedSearch = params.search?.trim();

  if (trimmedSearch) {
    query.set("search", trimmedSearch);
  }
  query.set("page", String(params.page));
  query.set("limit", String(params.limit));

  const response = await apiRequest<Theatre[] | RawPaginatedResponse>(
    `/theatres?${query.toString()}`,
  );

  if (Array.isArray(response)) {
    const filtered = trimmedSearch
      ? response.filter((theatre) =>
          theatre.name.toLowerCase().includes(trimmedSearch.toLowerCase()),
        )
      : response;
    const total = filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / params.limit));
    const safePage = Math.min(params.page, totalPages);
    const start = (safePage - 1) * params.limit;

    return {
      items: filtered.slice(start, start + params.limit),
      total,
      page: safePage,
      limit: params.limit,
      totalPages,
    };
  }

  const items = response.items ?? response.theatres ?? response.data ?? [];
  const total = response.total ?? items.length;
  const limit = response.limit ?? params.limit;
  const page = response.page ?? params.page;
  const totalPages =
    response.totalPages ??
    response.total_pages ??
    Math.max(1, Math.ceil(total / limit));

  return {
    items,
    total,
    page,
    limit,
    totalPages,
  };
}

