import { apiClient } from "../lib/api";

export type Candidate = {
  id: string;
  first_name: string;
  last_name: string;
  email: string | null;
  phone: string | null;
  location: string | null;
  linkedin_url: string | null;
  portfolio_url: string | null;
  current_title: string | null;
  current_company: string | null;
  gender: "M" | "F" | null;
  source: string;
  status: string;
  consent_given: boolean;
  owner_user_id: string | null;
  created_at: string;
  updated_at: string;
};

export type PaginatedCandidatesResponse = {
  items: Candidate[];
  total: number;
  next_cursor: string | null;
};

export type CandidateCreatePayload = {
  first_name: string;
  last_name: string;
  email?: string | null;
  phone?: string | null;
  location?: string | null;
  linkedin_url?: string | null;
  portfolio_url?: string | null;
  current_title?: string | null;
  current_company?: string | null;
  gender?: "M" | "F" | null;
  source: string;
  status?: string;
};

export type CandidateUpdatePayload = Partial<CandidateCreatePayload>;

export async function getCandidatesPaginated(params?: {
  skip?: number;
  limit?: number;
  after_id?: string | null;
}): Promise<PaginatedCandidatesResponse> {
  const response = await apiClient.get<PaginatedCandidatesResponse>("/api/candidates", {
    params: {
      skip: params?.skip ?? 0,
      limit: params?.limit ?? 100,
      ...(params?.after_id ? { after_id: params.after_id } : {}),
    },
  });
  return response.data;
}

/**
 * Legacy helper — returns just the candidate array.
 * Used by pages that load all candidates without pagination (Matching, Interviews, etc.).
 */
export async function getCandidates(params?: { skip?: number; limit?: number }): Promise<Candidate[]> {
  const response = await getCandidatesPaginated(params);
  return response.items;
}


export async function createCandidate(payload: CandidateCreatePayload): Promise<Candidate> {
  const response = await apiClient.post<Candidate>("/api/candidates", payload);
  return response.data;
}

export async function getCandidateById(candidateId: string): Promise<Candidate> {
  const response = await apiClient.get<Candidate>(`/api/candidates/${candidateId}`);
  return response.data;
}

export async function updateCandidate(candidateId: string, payload: CandidateUpdatePayload): Promise<Candidate> {
  const response = await apiClient.put<Candidate>(`/api/candidates/${candidateId}`, payload);
  return response.data;
}

export async function deleteCandidate(candidateId: string): Promise<void> {
  await apiClient.delete(`/api/candidates/${candidateId}`);
}
