export interface Theatre {
  id: number | string;
  name: string;
}

export interface GetTheatresParams {
  search?: string;
  page: number;
  limit: number;
}

export interface PaginatedTheatresResponse {
  items: Theatre[];
  total: number;
  page: number;
  limit: number;
  totalPages: number;
}

