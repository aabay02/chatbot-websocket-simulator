"""Configuration management module.

This module provides configuration management for the chatbot conversation
simulator application.
"""

import json
import os
from typing import Any, Dict


class Config:
    """Application configuration class."""
    
    def __init__(self, config_file: str = "config.json"):
        """Initialize configuration.

        Args:
            config_file: Path to the configuration JSON file.
        """
        self.config_file = config_file
        self._config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file.

        Returns:
            Configuration dictionary.
        """
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, FileNotFoundError):
                pass
        
        # Return default configuration if file doesn't exist or is invalid
        return self._get_default_config()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration.

        Returns:
            Default configuration dictionary.
        """
        return {
            "chatbot_settings": {
                "page_load_timeout": 30000,
                "interaction_timeout": 5000,
                "typing_delay": 100,
                "message_wait_time": 2000
            },
            "ai_settings": {
                "max_conversation_turns": 15,
                "response_timeout": 30,
                "analysis_model": "gemini-2.0-flash-exp"
            },
            "output_settings": {
                "conversations_dir": "conversations",
                "reports_dir": "reports",
                "logs_dir": "logs",
                "detailed_logging": True
            },
            "browser_settings": {
                "headless": False,
                "viewport": {
                    "width": 1280,
                    "height": 720
                },
                "user_agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) "
                              "Chrome/120.0.0.0 Safari/537.36")
            }
        }
    
    @property
    def test_site(self) -> Dict[str, Any]:
        """Get test site configuration."""
        return self._config.get("test_site", {})
    
    @property
    def chatbot_settings(self) -> Dict[str, Any]:
        """Get chatbot settings."""
        return self._config.get("chatbot_settings", {})
    
    @property
    def ai_settings(self) -> Dict[str, Any]:
        """Get AI settings."""
        return self._config.get("ai_settings", {})
    
    @property
    def output_settings(self) -> Dict[str, Any]:
        """Get output settings."""
        return self._config.get("output_settings", {})
    
    @property
    def browser_settings(self) -> Dict[str, Any]:
        """Get browser settings."""
        return self._config.get("browser_settings", {})
    
    @property
    def common_selectors(self) -> Dict:
        """Get common DOM selectors for chatbot detection."""
        return self.chatbot_settings.get('common_selectors', {})
    
    def get(self, key: str, default=None):
        """Get configuration value.

        Args:
            key: Configuration key.
            default: Default value if key not found.

        Returns:
            Configuration value or default.
        """
        return self._config.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Set configuration value.

        Args:
            key: Configuration key.
            value: Value to set.
        """
        self._config[key] = value
    
    def save(self) -> None:
        """Save configuration to file."""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(self._config, f, ensure_ascii=False, indent=4)
