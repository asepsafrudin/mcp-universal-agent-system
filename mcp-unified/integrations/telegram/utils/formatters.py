"""
Message Formatters

Formatter untuk Telegram messages.
"""

from typing import List, Dict, Any, Optional


class MessageFormatter:
***REMOVED***Formatter untuk Telegram messages."""
    
    @staticmethod
    def bold(text: str) -> str:
    ***REMOVED***Bold text."""
        return f"*{text}*"
    
    @staticmethod
    def italic(text: str) -> str:
    ***REMOVED***Italic text."""
        return f"_{text}_"
    
    @staticmethod
    def code(text: str, language: Optional[str] = None) -> str:
    ***REMOVED***Code block."""
        lang = language or ""
        return f"```{lang}\n{text}\n```"
    
    @staticmethod
    def inline_code(text: str) -> str:
    ***REMOVED***Inline code."""
        return f"`{text}`"
    
    @staticmethod
    def link(text: str, url: str) -> str:
    ***REMOVED***Link."""
        return f"[{text}]({url})"
    
    @staticmethod
    def bullet_list(items: List[str]) -> str:
    ***REMOVED***Bullet list."""
        return "\n".join(f"— {item}" for item in items)
    
    @staticmethod
    def numbered_list(items: List[str]) -> str:
    ***REMOVED***Numbered list."""
        return "\n".join(f"{i+1}. {item}" for i, item in enumerate(items))
    
    @staticmethod
    def quote(text: str) -> str:
    ***REMOVED***Quote text."""
        lines = text.split('\n')
        return "\n".join(f"> {line}" for line in lines)
    
    @staticmethod
    def status_emoji(status: str) -> str:
    ***REMOVED***Get status emoji."""
        emojis = {
            "success": "✅",
            "error": "❌",
            "warning": "⚠️",
            "info": "ℹ️",
            "pending": "⏳",
            "running": "🔄",
            "online": "🟢",
            "offline": "🔴",
        }
        return emojis.get(status.lower(), "•")
    
***REMOVED***
    def format_status(
        cls,
        title: str,
        items: Dict[str, Any]
    ) -> str:
    ***REMOVED***
        Format status message.
        
    ***REMOVED***
            title: Status title
            items: Status items dict
            
***REMOVED***
            Formatted message
    ***REMOVED***
        lines = [f"*{title}*", ""]
        
        for key, value in items.items():
            emoji = cls.status_emoji(str(value))
            lines.append(f"— {key}: {emoji} {value}")
        
        return "\n".join(lines)
