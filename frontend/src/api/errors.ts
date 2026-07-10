export class ApiError extends Error {
  code?: string;
  details?: unknown;
  status?: number;

  constructor(
    message: string,
    options: { code?: string; details?: unknown; status?: number } = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.code = options.code;
    this.details = options.details;
    this.status = options.status;
  }
}

export async function normalizeApiError(response: Response): Promise<ApiError> {
  try {
    const body: unknown = await response.json();

    if (isRecord(body) && typeof body.message === "string") {
      return new ApiError(body.message, {
        code: typeof body.code === "string" ? body.code : undefined,
        details: body.details,
        status: response.status,
      });
    }

    if (isRecord(body) && Array.isArray(body.detail)) {
      const firstDetail = body.detail[0];
      const message =
        isRecord(firstDetail) && typeof firstDetail.msg === "string"
          ? firstDetail.msg
          : "请求参数无效";
      return new ApiError(message, {
        details: body.detail,
        status: response.status,
      });
    }
  } catch {
    return new ApiError(`请求失败: ${response.status}`, {
      status: response.status,
    });
  }

  return new ApiError(`请求失败: ${response.status}`, {
    status: response.status,
  });
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
