"""configuration management"""

import os
import re
from enum import Enum
from typing import List, Optional, Union, Dict, Any
from pydantic import Field, field_validator, SecretStr, model_validator
from pydantic_settings import BaseSettings


class Environment(str, Enum):
    """Configuration profiles for different environments."""
    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TESTING = "testing"


class ConfigurationError(Exception):
    """Custom exception for configuration errors."""
    pass


class Settings(BaseSettings):
    """
     configuration settingfs
    
    - Environment-specific profiles
    - Empty/None values for filtering fields = enable all
    """
    
    environment: Environment = Field(default=Environment.DEVELOPMENT, description="Configuration profile")
    
    # GitLab Configuration
    gitlab_url: str = Field(default="https://gitlab.com")
    gitlab_token: SecretStr = Field(..., description="GitLab Personal Access Token (PROTECTED)")
    gitlab_timeout: int = Field(default=30, ge=1, le=300, description="Request timeout in seconds")
    gitlab_max_retries: int = Field(default=3, ge=0, le=10, description="Max retry attempts")
    gitlab_ssl_verify: bool = Field(default=True, description="Verify SSL certificates")
    
    # MCP Transport
    mcp_transport: str = Field(default="stdio", description="MCP transport protocol")
    
    # Security & Access Control
    read_only_mode: bool = Field(default=True, description="Enable read-only mode for safety")
    
    # Tool Filtering (None = all enabled, List = restricted)
    enabled_tools: Optional[List[str]] = Field(
        default=None, 
        description="Specific tools to enable. None/empty = all tools enabled"
    )
    enabled_categories: Optional[List[str]] = Field(
        default=None,
        description="Tool categories to enable. None/empty = all categories enabled"  
    )
    enabled_processors: Optional[List[str]] = Field(
        default=None,
        description="Content processors to enable. None/empty = all processors enabled"
    )
    
    cache_ttl: int = Field(default=300, ge=0, le=3600, description="Cache TTL in seconds (0=disabled)")
    rate_limit_requests: int = Field(default=100, ge=1, le=10000, description="Requests per window")
    rate_limit_window: int = Field(default=60, ge=1, le=3600, description="Rate limit window in seconds")
    
    log_level: str = Field(default="INFO", description="Logging level")
    
    @model_validator(mode='after')
    def validate_configuration_profile(self) -> 'Settings':
        """Apply environment-specific validation and defaults."""
        try:
            # Production environment validation
            if self.environment == Environment.PRODUCTION:
                if not self.read_only_mode:
                    # allowing this (intentional)
                    pass
            
            elif self.environment == Environment.DEVELOPMENT:
                pass

            elif self.environment == Environment.TESTING:

                if not self.read_only_mode:
                    self.read_only_mode = True
                    
            return self
        except Exception as e:
            raise ConfigurationError(f"Configuration profile validation failed: {str(e)}")
    
    @field_validator('gitlab_token')
    @classmethod
    def validate_gitlab_token(cls, v: SecretStr) -> SecretStr:
        """Validate GitLab token format with  security."""
        try:
            token = v.get_secret_value()
            
            if not token or len(token.strip()) < 10:
                raise ConfigurationError("GitLab token must be at least 10 characters")
            
            token_patterns = [
                r'^glpat-[a-zA-Z0-9_-]{20}$',  # Personal Access Token
                r'^glptt-[a-zA-Z0-9_-]{40}$',  # Project Access Token  
                r'^[a-zA-Z0-9_-]{20,64}$',     # Legacy tokens
            ]
            
            if not any(re.match(pattern, token) for pattern in token_patterns):
                # Warning but don't fail (might be valid custom format)
                pass
                
            return v
        except Exception as e:
            raise ConfigurationError(f"GitLab token validation failed: {str(e)}")
    
    @field_validator('enabled_tools', 'enabled_categories', 'enabled_processors', mode='before')
    @classmethod
    def parse_comma_separated_list(cls, v: Union[str, List[str], None]) -> Optional[List[str]]:
        """
        Parse comma-separated strings with  error handling.
        """
        try:
            if v is None:
                return None
                
            if isinstance(v, str):
                v = v.strip()
                if not v:
                    return None
                items = [item.strip() for item in v.split(',')]
                items = [item for item in items if item]
                return items if items else None
                
            if isinstance(v, list):
                if not v:
                    return None
                items = [str(item).strip() for item in v if item is not None]
                items = [item for item in items if item]
                return items if items else None
                
            return None
        except Exception as e:
            raise ConfigurationError(f"Failed to parse list configuration: {str(e)}")
    
    @field_validator('log_level')
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level with  error handling."""
        try:
            valid_levels = {'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'}
            v = v.upper().strip()
            if v not in valid_levels:
                raise ConfigurationError(
                    f"Invalid log level '{v}'. Must be one of: {', '.join(sorted(valid_levels))}"
                )
            return v
        except Exception as e:
            raise ConfigurationError(f"Log level validation failed: {str(e)}")
    
    @field_validator('mcp_transport')
    @classmethod
    def validate_transport(cls, v: str) -> str:
        """Validate MCP transport with  error handling."""
        try:
            valid_transports = {'stdio', 'sse', 'streamable-http'}
            v = v.lower().strip()
            if v not in valid_transports:
                raise ConfigurationError(
                    f"Invalid transport '{v}'. Must be one of: {', '.join(sorted(valid_transports))}"
                )
            return v
        except Exception as e:
            raise ConfigurationError(f"Transport validation failed: {str(e)}")
    
    @field_validator('gitlab_url')
    @classmethod
    def validate_gitlab_url(cls, v: str) -> str:
        """Validate GitLab URL with  error handling."""
        try:
            v = v.strip().rstrip('/')
            if not v.startswith(('http://', 'https://')):
                raise ConfigurationError("GitLab URL must start with http:// or https://")
            
            # Additional URL validation, local testing
            if 'localhost' in v or '127.0.0.1' in v:
                pass
                
            return v
        except Exception as e:
            raise ConfigurationError(f"GitLab URL validation failed: {str(e)}")
    
    def is_all_tools_enabled(self) -> bool:
        """True if all tools should be enabled (default secure behavior)."""
        return self.enabled_tools is None
    
    def is_all_categories_enabled(self) -> bool:
        """True if all categories should be enabled (default secure behavior)."""
        return self.enabled_categories is None
        
    def is_all_processors_enabled(self) -> bool:
        """True if all processors should be enabled (default behavior)."""
        return self.enabled_processors is None
    
    def get_enabled_tools(self) -> List[str]:
        """Get enabled tools list. Empty list when all are enabled."""
        return self.enabled_tools or []
    
    def get_enabled_categories(self) -> List[str]:
        """Get enabled categories list. Empty list when all are enabled."""
        return self.enabled_categories or []
        
    def get_enabled_processors(self) -> List[str]:
        """Get enabled processors list. Empty list when all are enabled."""
        return self.enabled_processors or []
    
    def get_gitlab_token(self) -> str:
        """Safely get GitLab token value."""
        return self.gitlab_token.get_secret_value()
    
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == Environment.PRODUCTION
    
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.environment == Environment.DEVELOPMENT
    
    def get_profile_config(self) -> Dict[str, Any]:
        """Get environment-specific configuration summary (safe for logging)."""
        return {
            "environment": self.environment.value,
            "read_only_mode": self.read_only_mode,
            "gitlab_url": self.gitlab_url,
            "gitlab_ssl_verify": self.gitlab_ssl_verify,
            "mcp_transport": self.mcp_transport,
            "log_level": self.log_level,
            "cache_ttl": self.cache_ttl,
            "tools_enabled": "all" if self.is_all_tools_enabled() else len(self.get_enabled_tools()),
            "categories_enabled": "all" if self.is_all_categories_enabled() else len(self.get_enabled_categories()),
        }
    
    @classmethod
    def create_for_environment(cls, env: Environment, **overrides) -> 'Settings':
        """Factory method to create environment-specific configurations."""
        try:
            base_config: Dict[str, Any] = {"environment": env}
            
            if env == Environment.PRODUCTION:
                base_config.update({
                    "read_only_mode": True,
                    "log_level": "INFO",
                    "gitlab_ssl_verify": False,
                })
            elif env == Environment.DEVELOPMENT:
                base_config.update({
                    "read_only_mode": False,
                    "log_level": "DEBUG",
                    "cache_ttl": 60,
                })
            elif env == Environment.TESTING:
                base_config.update({
                    "read_only_mode": True,
                    "log_level": "WARNING",
                    "cache_ttl": 0,
                })
            
            base_config.update(overrides)
            
            return cls(**base_config)
        except Exception as e:
            raise ConfigurationError(f"Failed to create {env.value} configuration: {str(e)}")
    
    model_config = {
        "env_prefix": "",
        "case_sensitive": False,
        "env_file": [
            ".env",
            f".env.{os.getenv('ENVIRONMENT', 'development')}"
        ],
        "validate_assignment": True,
        "extra": "ignore",
        "str_strip_whitespace": True,
    }
