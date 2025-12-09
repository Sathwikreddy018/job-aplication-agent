from fastapi import Depends, HTTPException, Header, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyHeader
from typing import Optional, Generator
import jwt
from datetime import datetime, timedelta
from loguru import logger

from app.config import get_settings
from app.core.supabase_client import SupabaseClient

settings = get_settings()

# Security schemes
bearer_scheme = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


# ============================================================
# SUPABASE CLIENT DEPENDENCY
# ============================================================

_supabase_client: Optional[SupabaseClient] = None


async def get_supabase() -> SupabaseClient:
    """
    Get Supabase client instance (singleton).
    
    Usage:
        @router.get("/example")
        async def example(supabase: SupabaseClient = Depends(get_supabase)):
            data = await supabase.query("table_name")
    """
    global _supabase_client
    
    if _supabase_client is None:
        _supabase_client = SupabaseClient(
            url=settings.supabase_url,
            key=settings.supabase_key
        )
        logger.info("Supabase client initialized")
    
    return _supabase_client


# ============================================================
# AUTHENTICATION DEPENDENCIES
# ============================================================

async def get_current_user_id(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    api_key: Optional[str] = Depends(api_key_header),
    x_user_id: Optional[str] = Header(default=None, alias="X-User-ID")
) -> str:
    """
    Get the current user ID from various authentication methods.
    
    Supports:
    1. Bearer token (JWT)
    2. API Key
    3. X-User-ID header (for development/testing)
    
    Usage:
        @router.get("/protected")
        async def protected_route(user_id: str = Depends(get_current_user_id)):
            return {"user_id": user_id}
    """
    
    # Method 1: Bearer Token (JWT)
    if credentials:
        try:
            token = credentials.credentials
            payload = _decode_jwt_token(token)
            user_id = payload.get("sub") or payload.get("user_id")
            
            if user_id:
                logger.debug(f"Authenticated via JWT: {user_id}")
                return user_id
                
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired",
                headers={"WWW-Authenticate": "Bearer"}
            )
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid JWT token: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token",
                headers={"WWW-Authenticate": "Bearer"}
            )
    
    # Method 2: API Key
    if api_key:
        user_id = await _validate_api_key(api_key)
        if user_id:
            logger.debug(f"Authenticated via API key: {user_id}")
            return user_id
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key"
            )
    
    # Method 3: X-User-ID Header (Development/Testing Only)
    if x_user_id and settings.debug:
        logger.warning(f"Using X-User-ID header (debug mode): {x_user_id}")
        return x_user_id
    
    # No authentication provided
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"}
    )


async def get_optional_user_id(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    api_key: Optional[str] = Depends(api_key_header),
    x_user_id: Optional[str] = Header(default=None, alias="X-User-ID")
) -> Optional[str]:
    """
    Get current user ID if authenticated, otherwise return None.
    
    Useful for endpoints that work both authenticated and anonymously.
    
    Usage:
        @router.get("/public-or-private")
        async def mixed_route(user_id: Optional[str] = Depends(get_optional_user_id)):
            if user_id:
                return {"message": "Authenticated", "user_id": user_id}
            return {"message": "Anonymous access"}
    """
    try:
        return await get_current_user_id(request, credentials, api_key, x_user_id)
    except HTTPException:
        return None


# ============================================================
# JWT TOKEN HELPERS
# ============================================================

def _decode_jwt_token(token: str) -> dict:
    """
    Decode and validate a JWT token.
    
    Supports both custom JWT and Supabase JWT tokens.
    """
    try:
        # Try decoding with our secret first
        payload = jwt.decode(
            token,
            settings.supabase_key,  # Using Supabase key as JWT secret
            algorithms=["HS256"],
            options={"verify_exp": True}
        )
        return payload
        
    except jwt.InvalidSignatureError:
        # Try without verification (for Supabase tokens)
        # In production, verify against Supabase's public key
        try:
            payload = jwt.decode(
                token,
                options={"verify_signature": False}
            )
            
            # Manually check expiration
            exp = payload.get("exp")
            if exp and datetime.utcnow().timestamp() > exp:
                raise jwt.ExpiredSignatureError("Token expired")
            
            return payload
            
        except Exception:
            raise jwt.InvalidTokenError("Could not decode token")


def create_access_token(
    user_id: str,
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Create a JWT access token for a user.
    
    Usage:
        token = create_access_token(user_id="123", expires_delta=timedelta(hours=24))
    """
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=24)
    
    payload = {
        "sub": user_id,
        "user_id": user_id,
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "access"
    }
    
    token = jwt.encode(
        payload,
        settings.supabase_key,
        algorithm="HS256"
    )
    
    return token


def create_refresh_token(user_id: str) -> str:
    """
    Create a refresh token for a user.
    """
    expire = datetime.utcnow() + timedelta(days=30)
    
    payload = {
        "sub": user_id,
        "user_id": user_id,
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "refresh"
    }
    
    token = jwt.encode(
        payload,
        settings.supabase_key,
        algorithm="HS256"
    )
    
    return token


# ============================================================
# API KEY VALIDATION
# ============================================================

async def _validate_api_key(api_key: str) -> Optional[str]:
    """
    Validate an API key and return the associated user ID.
    
    In a production system, API keys would be stored in the database.
    For simplicity, we'll use a basic validation here.
    """
    # Simple format: user_id:secret
    # In production, store hashed API keys in database
    
    if not api_key or ":" not in api_key:
        return None
    
    try:
        parts = api_key.split(":", 1)
        if len(parts) != 2:
            return None
        
        user_id, secret = parts
        
        # In production, validate against stored hashed keys
        # For now, just return the user_id if format is valid
        if len(user_id) > 0 and len(secret) >= 16:
            return user_id
        
        return None
        
    except Exception:
        return None


# ============================================================
# RATE LIMITING DEPENDENCY
# ============================================================

class RateLimiter:
    """
    Simple in-memory rate limiter.
    
    For production, use Redis-based rate limiting.
    """
    
    def __init__(self):
        self.requests: dict = {}  # {key: [(timestamp, count)]}
    
    def _clean_old_entries(self, key: str, window_seconds: int):
        """Remove entries older than the window."""
        if key not in self.requests:
            return
        
        cutoff = datetime.utcnow().timestamp() - window_seconds
        self.requests[key] = [
            (ts, count) for ts, count in self.requests[key]
            if ts > cutoff
        ]
    
    def is_allowed(
        self,
        key: str,
        max_requests: int,
        window_seconds: int
    ) -> bool:
        """Check if request is allowed under rate limit."""
        self._clean_old_entries(key, window_seconds)
        
        if key not in self.requests:
            self.requests[key] = []
        
        current_count = sum(count for _, count in self.requests[key])
        
        if current_count >= max_requests:
            return False
        
        # Add new request
        now = datetime.utcnow().timestamp()
        self.requests[key].append((now, 1))
        
        return True
    
    def get_remaining(
        self,
        key: str,
        max_requests: int,
        window_seconds: int
    ) -> int:
        """Get remaining requests in current window."""
        self._clean_old_entries(key, window_seconds)
        
        if key not in self.requests:
            return max_requests
        
        current_count = sum(count for _, count in self.requests[key])
        return max(0, max_requests - current_count)


# Global rate limiter instance
_rate_limiter = RateLimiter()


async def check_rate_limit(
    request: Request,
    user_id: Optional[str] = None
):
    """
    Check rate limit for the current request.
    
    Limits:
    - Authenticated: 100 requests per minute
    - Anonymous: 20 requests per minute
    
    Usage:
        @router.get("/limited")
        async def limited_route(
            user_id: str = Depends(get_current_user_id),
            _: None = Depends(check_rate_limit)
        ):
            return {"message": "OK"}
    """
    # Determine rate limit key
    if user_id:
        key = f"user:{user_id}"
        max_requests = 100
    else:
        # Use IP address for anonymous users
        client_ip = request.client.host if request.client else "unknown"
        key = f"ip:{client_ip}"
        max_requests = 20
    
    window_seconds = 60  # 1 minute window
    
    if not _rate_limiter.is_allowed(key, max_requests, window_seconds):
        remaining = _rate_limiter.get_remaining(key, max_requests, window_seconds)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={
                "X-RateLimit-Limit": str(max_requests),
                "X-RateLimit-Remaining": str(remaining),
                "X-RateLimit-Reset": str(window_seconds)
            }
        )


def rate_limit(max_requests: int = 60, window_seconds: int = 60):
    """
    Create a custom rate limit dependency.
    
    Usage:
        @router.get("/custom-limited")
        async def custom_limited(
            _: None = Depends(rate_limit(max_requests=10, window_seconds=60))
        ):
            return {"message": "OK"}
    """
    async def _rate_limit_dependency(
        request: Request,
        user_id: Optional[str] = Depends(get_optional_user_id)
    ):
        if user_id:
            key = f"user:{user_id}"
        else:
            client_ip = request.client.host if request.client else "unknown"
            key = f"ip:{client_ip}"
        
        if not _rate_limiter.is_allowed(key, max_requests, window_seconds):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded"
            )
    
    return _rate_limit_dependency


# ============================================================
# PAGINATION DEPENDENCY
# ============================================================

class PaginationParams:
    """Pagination parameters."""
    
    def __init__(
        self,
        page: int = 1,
        page_size: int = 20,
        offset: Optional[int] = None
    ):
        self.page = max(1, page)
        self.page_size = min(max(1, page_size), 100)  # Max 100 per page
        
        # Calculate offset
        if offset is not None:
            self.offset = max(0, offset)
        else:
            self.offset = (self.page - 1) * self.page_size
        
        self.limit = self.page_size


async def get_pagination(
    page: int = 1,
    page_size: int = 20,
    offset: Optional[int] = None
) -> PaginationParams:
    """
    Get pagination parameters from query params.
    
    Usage:
        @router.get("/items")
        async def list_items(pagination: PaginationParams = Depends(get_pagination)):
            items = await db.query(limit=pagination.limit, offset=pagination.offset)
            return {"items": items, "page": pagination.page}
    """
    return PaginationParams(page=page, page_size=page_size, offset=offset)


# ============================================================
# SORTING DEPENDENCY
# ============================================================

class SortingParams:
    """Sorting parameters."""
    
    ALLOWED_FIELDS = {
        "created_at", "updated_at", "title", "company",
        "score", "status", "applied_at", "posted_at"
    }
    
    def __init__(
        self,
        sort_by: str = "created_at",
        sort_order: str = "desc"
    ):
        # Validate sort field
        self.sort_by = sort_by if sort_by in self.ALLOWED_FIELDS else "created_at"
        
        # Validate sort order
        self.sort_order = sort_order.lower()
        if self.sort_order not in ("asc", "desc"):
            self.sort_order = "desc"
        
        self.ascending = self.sort_order == "asc"


async def get_sorting(
    sort_by: str = "created_at",
    sort_order: str = "desc"
) -> SortingParams:
    """
    Get sorting parameters from query params.
    
    Usage:
        @router.get("/items")
        async def list_items(sorting: SortingParams = Depends(get_sorting)):
            items = await db.query(order_by=sorting.sort_by, ascending=sorting.ascending)
    """
    return SortingParams(sort_by=sort_by, sort_order=sort_order)


# ============================================================
# REQUEST VALIDATION HELPERS
# ============================================================

async def validate_uuid(
    id: str,
    field_name: str = "id"
) -> str:
    """
    Validate that a string is a valid UUID.
    """
    import re
    
    uuid_pattern = re.compile(
        r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
        re.IGNORECASE
    )
    
    if not uuid_pattern.match(id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {field_name} format. Expected UUID."
        )
    
    return id


def require_fields(*fields: str):
    """
    Create a dependency that validates required fields exist.
    
    Usage:
        @router.post("/example")
        async def example(
            data: dict,
            _: None = Depends(require_fields("name", "email"))
        ):
            pass
    """
    async def _validate_fields(request: Request):
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON body"
            )
        
        missing = [f for f in fields if f not in body or body[f] is None]
        
        if missing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Missing required fields: {', '.join(missing)}"
            )
    
    return _validate_fields


# ============================================================
# LOGGING DEPENDENCY
# ============================================================

async def log_request(request: Request):
    """
    Log incoming request details.
    
    Usage:
        @router.get("/logged")
        async def logged_route(_: None = Depends(log_request)):
            return {"message": "OK"}
    """
    logger.info(
        f"Request: {request.method} {request.url.path} "
        f"- Client: {request.client.host if request.client else 'unknown'}"
    )