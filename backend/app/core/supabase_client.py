from typing import Optional, List, Dict, Any, Union
import httpx
from loguru import logger


class SupabaseClient:
    """
    Async Supabase client for database operations and file storage.
    Uses Supabase's REST API directly for lightweight async operations.
    """
    
    def __init__(self, url: str, key: str):
        """
        Initialize Supabase client.
        
        Args:
            url: Supabase project URL (e.g., https://xxx.supabase.co)
            key: Supabase anon/service key
        """
        # Sanitize inputs: strip whitespace and trailing slashes from URL,
        # and trim the API key. This prevents accidental spaces in `.env`
        # from producing invalid requests.
        self.url = (url or "").strip().rstrip("/")
        self.key = (key or "").strip()

        # Basic validation
        if not self.url.startswith("http"):
            logger.error(f"Invalid Supabase URL provided: {url!r}")
            raise ValueError("Invalid Supabase URL")
        if not self.key:
            logger.error("Empty Supabase key provided")
            raise ValueError("Supabase key is required")
        
        # API endpoints
        self.rest_url = f"{self.url}/rest/v1"
        self.storage_url = f"{self.url}/storage/v1"
        self.auth_url = f"{self.url}/auth/v1"
        
        # Default headers
        self.headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation"
        }
        
        # HTTP client
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=30.0,
                headers=self.headers
            )
        return self._client
    
    async def close(self):
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None
    
    # ============================================================
    # DATABASE OPERATIONS
    # ============================================================
    
    async def query(
        self,
        table: str,
        filters: Optional[Dict[str, Any]] = None,
        select: str = "*",
        order_by: Optional[str] = None,
        ascending: bool = True,
        limit: Optional[int] = None,
        offset: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Query records from a table.
        
        Args:
            table: Table name
            filters: Dictionary of column:value filters
            select: Columns to select (default: "*")
            order_by: Column to order by
            ascending: Sort order (True = ASC, False = DESC)
            limit: Maximum number of records
            offset: Number of records to skip
        
        Returns:
            List of records as dictionaries
        """
        client = await self._get_client()
        
        # Build URL with query parameters
        url = f"{self.rest_url}/{table}?select={select}"
        
        # Add filters
        if filters:
            for column, value in filters.items():
                if value is None:
                    url += f"&{column}=is.null"
                elif isinstance(value, bool):
                    url += f"&{column}=eq.{str(value).lower()}"
                elif isinstance(value, (list, tuple)):
                    values = ",".join(str(v) for v in value)
                    url += f"&{column}=in.({values})"
                elif isinstance(value, dict):
                    for op, val in value.items():
                        url += f"&{column}={op}.{val}"
                else:
                    url += f"&{column}=eq.{value}"
        
        # Add ordering
        if order_by:
            direction = "asc" if ascending else "desc"
            url += f"&order={order_by}.{direction}"
        
        # Add pagination
        if limit:
            url += f"&limit={limit}"
        if offset:
            url += f"&offset={offset}"
        
        try:
            response = await client.get(url)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Query error: {e.response.text}")
            raise Exception(f"Database query failed: {e.response.text}")
        except Exception as e:
            logger.error(f"Query error: {e}")
            raise
    
    async def get_by_id(
        self,
        table: str,
        id: str,
        select: str = "*"
    ) -> Optional[Dict[str, Any]]:
        """Get a single record by ID."""
        results = await self.query(
            table=table,
            filters={"id": id},
            select=select,
            limit=1
        )
        return results[0] if results else None
    
    async def insert(
        self,
        table: str,
        data: Union[Dict[str, Any], List[Dict[str, Any]]]
    ) -> List[Dict[str, Any]]:
        """Insert one or more records."""
        client = await self._get_client()
        url = f"{self.rest_url}/{table}"
        
        records = data if isinstance(data, list) else [data]
        
        try:
            response = await client.post(url, json=records)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Insert error: {e.response.text}")
            raise Exception(f"Database insert failed: {e.response.text}")
        except Exception as e:
            logger.error(f"Insert error: {e}")
            raise
    
    async def update(
        self,
        table: str,
        id: str,
        data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update a record by ID."""
        client = await self._get_client()
        url = f"{self.rest_url}/{table}?id=eq.{id}"
        
        try:
            response = await client.patch(url, json=data)
            response.raise_for_status()
            results = response.json()
            return results[0] if results else None
        except httpx.HTTPStatusError as e:
            logger.error(f"Update error: {e.response.text}")
            raise Exception(f"Database update failed: {e.response.text}")
        except Exception as e:
            logger.error(f"Update error: {e}")
            raise
    
    async def upsert(
        self,
        table: str,
        data: Union[Dict[str, Any], List[Dict[str, Any]]],
        on_conflict: str = "id"
    ) -> List[Dict[str, Any]]:
        """Insert or update records (upsert)."""
        client = await self._get_client()
        url = f"{self.rest_url}/{table}?on_conflict={on_conflict}"
        
        headers = {
            **self.headers,
            "Prefer": "resolution=merge-duplicates,return=representation"
        }
        
        records = data if isinstance(data, list) else [data]
        
        try:
            response = await client.post(url, json=records, headers=headers)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Upsert error: {e.response.text}")
            raise Exception(f"Database upsert failed: {e.response.text}")
        except Exception as e:
            logger.error(f"Upsert error: {e}")
            raise
    
    async def delete(
        self,
        table: str,
        id: str
    ) -> bool:
        """Delete a record by ID."""
        client = await self._get_client()
        url = f"{self.rest_url}/{table}?id=eq.{id}"
        
        try:
            response = await client.delete(url)
            response.raise_for_status()
            return True
        except httpx.HTTPStatusError as e:
            logger.error(f"Delete error: {e.response.text}")
            raise Exception(f"Database delete failed: {e.response.text}")
        except Exception as e:
            logger.error(f"Delete error: {e}")
            raise
    
    async def delete_where(
        self,
        table: str,
        condition: Union[str, Dict[str, Any]]
    ) -> int:
        """Delete records matching a condition."""
        client = await self._get_client()
        
        url = f"{self.rest_url}/{table}?"
        
        if isinstance(condition, dict):
            parts = []
            for column, value in condition.items():
                if isinstance(value, dict):
                    for op, val in value.items():
                        parts.append(f"{column}={op}.{val}")
                else:
                    parts.append(f"{column}=eq.{value}")
            url += "&".join(parts)
        else:
            url += condition
        
        headers = {**self.headers, "Prefer": "count=exact"}
        
        try:
            response = await client.delete(url, headers=headers)
            response.raise_for_status()
            
            content_range = response.headers.get("content-range", "")
            if "/" in content_range:
                total = content_range.split("/")[-1]
                return int(total) if total != "*" else 0
            
            return len(response.json()) if response.text else 0
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Delete where error: {e.response.text}")
            raise Exception(f"Database delete failed: {e.response.text}")
        except Exception as e:
            logger.error(f"Delete where error: {e}")
            raise
    
    async def count(
        self,
        table: str,
        filters: Optional[Dict[str, Any]] = None
    ) -> int:
        """Count records in a table."""
        client = await self._get_client()
        
        url = f"{self.rest_url}/{table}?select=count"
        
        if filters:
            for column, value in filters.items():
                if value is None:
                    url += f"&{column}=is.null"
                else:
                    url += f"&{column}=eq.{value}"
        
        headers = {**self.headers, "Prefer": "count=exact"}
        
        try:
            response = await client.head(url, headers=headers)
            content_range = response.headers.get("content-range", "0-0/0")
            total = content_range.split("/")[-1]
            return int(total) if total != "*" else 0
        except Exception as e:
            logger.error(f"Count error: {e}")
            return 0
    
    async def rpc(
        self,
        function_name: str,
        params: Optional[Dict[str, Any]] = None
    ) -> Any:
        """Call a Postgres function (RPC)."""
        client = await self._get_client()
        url = f"{self.rest_url}/rpc/{function_name}"
        
        try:
            response = await client.post(url, json=params or {})
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"RPC error: {e.response.text}")
            raise Exception(f"RPC call failed: {e.response.text}")
        except Exception as e:
            logger.error(f"RPC error: {e}")
            raise
    
    # ============================================================
    # STORAGE OPERATIONS
    # ============================================================
    
    async def upload_file(
        self,
        bucket: str,
        path: str,
        content: bytes,
        content_type: str = "application/octet-stream",
        upsert: bool = True
    ) -> str:
        """
        Upload a file to Supabase Storage.
        
        Returns:
            Public URL of uploaded file
        """
        client = await self._get_client()
        url = f"{self.storage_url}/object/{bucket}/{path}"
        
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": content_type,
            "x-upsert": str(upsert).lower()
        }
        
        try:
            response = await client.post(url, content=content, headers=headers)
            response.raise_for_status()
            return f"{self.storage_url}/object/public/{bucket}/{path}"
        except httpx.HTTPStatusError as e:
            logger.error(f"Upload error: {e.response.text}")
            raise Exception(f"File upload failed: {e.response.text}")
        except Exception as e:
            logger.error(f"Upload error: {e}")
            raise
    
    async def download_file(
        self,
        bucket: str,
        path: str
    ) -> bytes:
        """Download a file from Supabase Storage."""
        client = await self._get_client()
        
        if path.startswith("http"):
            url = path
        else:
            url = f"{self.storage_url}/object/{bucket}/{path}"
        
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}"
        }
        
        try:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.content
        except httpx.HTTPStatusError as e:
            logger.error(f"Download error: {e.response.text}")
            raise Exception(f"File download failed: {e.response.text}")
        except Exception as e:
            logger.error(f"Download error: {e}")
            raise
    
    async def delete_file(
        self,
        bucket: str,
        path: str
    ) -> bool:
        """Delete a file from Supabase Storage."""
        client = await self._get_client()
        url = f"{self.storage_url}/object/{bucket}/{path}"
        
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}"
        }
        
        try:
            response = await client.delete(url, headers=headers)
            response.raise_for_status()
            return True
        except httpx.HTTPStatusError as e:
            logger.error(f"Delete file error: {e.response.text}")
            raise Exception(f"File delete failed: {e.response.text}")
        except Exception as e:
            logger.error(f"Delete file error: {e}")
            raise
    
    async def list_files(
        self,
        bucket: str,
        path: str = "",
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """List files in a storage bucket."""
        client = await self._get_client()
        url = f"{self.storage_url}/object/list/{bucket}"
        
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json"
        }
        
        body = {
            "prefix": path,
            "limit": limit,
            "offset": offset
        }
        
        try:
            response = await client.post(url, json=body, headers=headers)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"List files error: {e.response.text}")
            return []
        except Exception as e:
            logger.error(f"List files error: {e}")
            return []
    
    async def get_public_url(self, bucket: str, path: str) -> str:
        """Get the public URL for a file."""
        return f"{self.storage_url}/object/public/{bucket}/{path}"
    
    async def create_signed_url(
        self,
        bucket: str,
        path: str,
        expires_in: int = 3600
    ) -> str:
        """Create a signed URL for temporary access."""
        client = await self._get_client()
        url = f"{self.storage_url}/object/sign/{bucket}/{path}"
        
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json"
        }
        
        body = {"expiresIn": expires_in}
        
        try:
            response = await client.post(url, json=body, headers=headers)
            response.raise_for_status()
            data = response.json()
            return f"{self.storage_url}{data['signedURL']}"
        except httpx.HTTPStatusError as e:
            logger.error(f"Signed URL error: {e.response.text}")
            raise Exception(f"Failed to create signed URL: {e.response.text}")
        except Exception as e:
            logger.error(f"Signed URL error: {e}")
            raise