/**
 * Patshala AI — API Client
 *
 * Centralized HTTP client for backend communication.
 * Handles auth headers, error formatting, and base URL configuration.
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

export class ApiError extends Error {
  constructor(
    public status: number,
    public message: string,
    public data?: unknown
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface RequestOptions extends RequestInit {
  token?: string;
}

async function request<T>(
  endpoint: string,
  options: RequestOptions = {}
): Promise<T> {
  const { token, headers: customHeaders, ...fetchOptions } = options;

  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...customHeaders,
  };

  if (token) {
    (headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...fetchOptions,
      headers,
    });
  } catch (error) {
    console.error("API request failed:", error);
    throw new ApiError(
      503,
      "Backend server is unavailable. Please verify the API service is running.",
      error
    );
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    let msg = errorData.message || `Request failed with status ${response.status}`;
    if (response.status === 401) {
      msg = "Authentication session expired. Please sign in again.";
    } else if (response.status === 403) {
      msg = "Access denied. You do not have permission to perform this action.";
    } else if (response.status === 422) {
      msg = "Validation failed. Please verify submitted values.";
    } else if (response.status === 500) {
      msg = "Internal server error. AI process or query handler failed.";
    }
    throw new ApiError(
      response.status,
      msg,
      errorData
    );
  }

  // Handle 204 No Content
  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

/**
 * Upload a file with multipart/form-data.
 * Separate from `request` because it doesn't set Content-Type
 * (browser sets it with boundary automatically).
 */
async function uploadFile<T>(
  endpoint: string,
  formData: FormData,
  token?: string
): Promise<T> {
  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: "POST",
      headers,
      body: formData,
    });
  } catch (error) {
    console.error("API file upload failed:", error);
    throw new ApiError(
      503,
      "Backend server is unavailable. Please verify the API service is running.",
      error
    );
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    let msg = errorData.message || "Upload failed";
    if (response.status === 401) {
      msg = "Authentication session expired. Please sign in again.";
    } else if (response.status === 403) {
      msg = "Access denied. You do not have permission to perform this upload.";
    } else if (response.status === 422) {
      msg = "Invalid PDF upload. The file structure or size is invalid.";
    } else if (response.status === 500) {
      msg = "Internal server error. PDF processing or database recording failed.";
    } else if (response.status === 503) {
      msg = "Storage service is currently unavailable.";
    }
    throw new ApiError(
      response.status,
      msg,
      errorData
    );
  }

  return response.json();
}

export const apiClient = {
  get: <T>(endpoint: string, options?: RequestOptions) =>
    request<T>(endpoint, { ...options, method: "GET" }),

  post: <T>(endpoint: string, body?: unknown, options?: RequestOptions) =>
    request<T>(endpoint, {
      ...options,
      method: "POST",
      body: body ? JSON.stringify(body) : undefined,
    }),

  put: <T>(endpoint: string, body?: unknown, options?: RequestOptions) =>
    request<T>(endpoint, {
      ...options,
      method: "PUT",
      body: body ? JSON.stringify(body) : undefined,
    }),

  delete: <T>(endpoint: string, options?: RequestOptions) =>
    request<T>(endpoint, { ...options, method: "DELETE" }),

  upload: <T>(endpoint: string, formData: FormData, token?: string) =>
    uploadFile<T>(endpoint, formData, token),
};
