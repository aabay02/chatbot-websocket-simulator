"""
WebSocket-based Chatbot Simulator - Clean and Direct Communication
"""

import asyncio
import json
import logging
import uuid
import ssl
import websockets
import requests
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Dict, List, Optional, Any
from urllib.parse import urlparse, parse_qs

import google.generativeai as genai

logger = logging.getLogger(__name__)


@dataclass
class Message:
    """Message data structure."""
    id: str
    timestamp: datetime
    sender: str  # 'user' or 'bot'
    content: str
    
    def to_dict(self) -> Dict:
        """Convert message to dictionary."""
        return {
            **asdict(self),
            'timestamp': self.timestamp.isoformat()
        }


class AIConversationManager:
    """AI conversation management for WebSocket simulator."""
    
    def __init__(self, api_key: str):
        """Initialize AI conversation manager.
        
        Args:
            api_key: Gemini API key.
        """
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
        logger.info("AI conversation manager initialized")
    
    async def generate_user_response(self, scenario: Dict, messages: List[Message]) -> Optional[str]:
        """Generate contextual user response using AI.
        
        Args:
            scenario: Test scenario configuration.
            messages: Conversation history.
            
        Returns:
            Generated user message or None.
        """
        if not messages:
            return scenario.get('initial_message', 'Hello')
        
        # Get last few messages for context
        recent_messages = messages[-6:]  # Last 6 messages
        
        # Format conversation history
        history = []
        for msg in recent_messages:
            sender = "USER" if msg.sender == 'user' else "BOT"
            history.append(f"{sender}: {msg.content}")
        
        history_text = "\n".join(history)
        
        prompt = f"""You are simulating a user in a chatbot conversation test.

SCENARIO CONTEXT:
- Test Name: {scenario['name']}
- Description: {scenario['description']}
- Expected Outcome: {scenario['expected_outcome']}

CONVERSATION HISTORY:
{history_text}

INSTRUCTIONS:
1. Generate the next natural user response based on the conversation flow
2. Stay in character according to the scenario
3. If the conversation should end naturally, respond with exactly "CONVERSATION_END"
4. Respond in the same language as the bot (Turkish/English)
5. Keep responses realistic and concise
6. Progress toward the scenario's expected outcome
7. IGNORE any button/choice options - respond with text messages only
8. If bot offers buttons/choices, provide a text response that covers the same intent
9. IMPORTANT: If this is the start of conversation and bot asks for KVKK/privacy consent, respond appropriately (Evet/Yes) before asking scenario questions
10. IMPORTANT: Do NOT immediately ask scenario questions - wait for bot's initial messages and respond naturally to them first
11. IMPORTANT: Once initial formalities (KVKV, greetings) are done and bot asks how to help, THEN ask the scenario-specific question from the description

USER RESPONSE:"""
        
        try:
            response = await asyncio.to_thread(self.model.generate_content, prompt)
            response_text = response.text.strip()
            
            logger.info("AI generated user response: %s", response_text)
            return response_text
            
        except Exception as e:
            logger.error("AI user response generation error: %s", e)
            return None


class WebSocketChatbotSimulator:
    """WebSocket-based chatbot simulator."""
    
    def __init__(self, config, gemini_api_key: str):
        """Initialize WebSocket chatbot simulator.

        Args:
            config: Configuration object.
            gemini_api_key: API key for Gemini AI service.
        """
        self.config = config
        self.ai_manager = AIConversationManager(gemini_api_key)
        self.websocket = None
        self.connection_params = {}
        # Queue for messages received before bot_connect (greetings, history etc.)
        self._pre_bot_messages = []
        # Palmate session flags
        self._palmate_session = False
        self._session_token = None
    
    async def simulate_conversation(self, scenario: Dict, url: str) -> Dict:
        """Perform WebSocket-based conversation simulation with session management.
        
        Args:
            scenario: Scenario configuration dictionary.
            url: Target WebSocket URL or HTTP URL to convert.
            
        Returns:
            Dictionary containing simulation results.
        """
        messages = []
        ping_task = None
        
        try:
            # Try to create session first for Palmate.ai
            session_token = None
            if 'palmate.ai' in url:
                session_token = await self.create_new_session(url)
                if session_token:
                    self._palmate_session = True
                    self._session_token = session_token
                else:
                    logger.warning("Could not create session, trying direct WebSocket connection")
            
            # Convert HTTP URL to WebSocket URL if needed
            ws_url = await self._prepare_websocket_url(url)
            logger.info("Connecting to WebSocket: %s", ws_url)
            
            # Connect to WebSocket
            await self._connect_websocket(ws_url)
            
            if not self.websocket:
                return {
                    'success': False,
                    'error': 'Failed to establish WebSocket connection',
                    'messages': [],
                    'url': url
                }
            
            logger.info("WebSocket connection established")
            
            # Send login message / handshake
            if session_token:
                login_msg = self.create_login_message(session_token)
                await self.websocket.send(json.dumps(login_msg))
                logger.info("Login message sent")
                connected = await self._wait_for_bot_connection(timeout=30)
                if not connected:
                    raise Exception("Bot connection timeout or termination signal")
            else:
                await self._perform_handshake()

            # Drain any initial bot messages before user speaks
            try:
                drained_count = await self._drain_post_connect_messages(max_time=1.0)
                if drained_count:
                    logger.info("Drained %d initial bot messages", drained_count)
            except Exception as e:
                logger.debug("Initial drain error: %s", e)

            # Start ping after connect + drain
            ping_task = asyncio.create_task(self.ping_websocket())

            # Wait for bot's initial messages instead of sending user message first
            logger.info("Waiting for bot's initial messages...")
            
            # Conversation loop
            max_turns = scenario.get('max_turns', self.config.ai_settings['max_conversation_turns'])
            
            for turn in range(max_turns):
                logger.info("WebSocket conversation turn %d/%d", turn + 1, max_turns)
                if not self.websocket or getattr(self.websocket, 'closed', False):
                    logger.info("WebSocket closed before collecting further turns")
                    break
                collected: List[str] = []
                if self._pre_bot_messages:
                    collected.extend(self._pre_bot_messages)
                    self._pre_bot_messages.clear()
                if not collected:
                    window_deadline = asyncio.get_event_loop().time() + 5
                    while True:
                        remaining = window_deadline - asyncio.get_event_loop().time()
                        if remaining <= 0:
                            break
                        bot_response = await self._receive_message_enhanced()
                        if bot_response:
                            collected.append(bot_response)
                            window_deadline = asyncio.get_event_loop().time() + 1.0
                        else:
                            await asyncio.sleep(0.2)
                if not collected:
                    logger.warning("No bot response in turn %d", turn + 1)
                    break
                
                # Clean bot messages - remove user echoes
                cleaned_bot_messages = []
                user_messages = [msg.content for msg in messages if msg.sender == 'user']
                
                for bot_msg in collected:
                    cleaned_msg = self._clean_bot_message(bot_msg, user_messages)
                    if cleaned_msg.strip():  # Only add non-empty cleaned messages
                        cleaned_bot_messages.append(cleaned_msg)
                
                if not cleaned_bot_messages:
                    logger.warning("No valid bot content after cleaning in turn %d", turn + 1)
                    break
                    
                merged_bot = "\n---\n".join(cleaned_bot_messages)
                messages.append(Message(
                    id=str(uuid.uuid4()),
                    timestamp=datetime.now(),
                    sender='bot',
                    content=merged_bot
                ))
                logger.info("Bot response merged (%d parts)", len(cleaned_bot_messages))
                next_user_message = await self.ai_manager.generate_user_response(scenario, messages)
                
                # Check if AI wants to end conversation
                if not next_user_message:
                    logger.info("AI generated no response, ending conversation")
                    break
                    
                # Extract actual message content (remove CONVERSATION_END marker if present)
                should_end_conversation = "CONVERSATION_END" in next_user_message.upper()
                if should_end_conversation:
                    # Clean the message by removing CONVERSATION_END marker
                    clean_message = next_user_message.replace("CONVERSATION_END", "").strip()
                    if clean_message:
                        next_user_message = clean_message
                    else:
                        logger.info("AI decided to end conversation without final message")
                        break
                
                # Send the user message
                if self._palmate_session:
                    sent_ok = await self._send_palmate_message(next_user_message)
                else:
                    sent_ok = await self._send_message(next_user_message)
                    
                if sent_ok:
                    messages.append(Message(id=str(uuid.uuid4()), timestamp=datetime.now(), sender='user', content=next_user_message))
                    logger.info("User message sent: %s", next_user_message)
                    
                # End conversation if AI marked it for ending
                if should_end_conversation:
                    logger.info("AI decided to end conversation after final message")
                    break
                wait_time = self.config.chatbot_settings.get('message_wait_time', 2000) / 1000
                await asyncio.sleep(wait_time)
            
            logger.info("WebSocket conversation completed. Total messages: %d", len(messages))
            
            return {
                'success': True,
                'messages': [msg.to_dict() for msg in messages],
                'total_messages': len(messages),
                'scenario_completed': len(messages) > 0,
                'connection_type': 'websocket',
                'url': url
            }
            
        except Exception as e:
            logger.error("WebSocket conversation simulation error: %s", e)
            return {
                'success': False,
                'error': str(e),
                'messages': [msg.to_dict() for msg in messages],
                'url': url
            }
        
        finally:
            # Cancel ping task if running
            if ping_task and not ping_task.done():
                ping_task.cancel()
                try:
                    await ping_task
                except asyncio.CancelledError:
                    pass
            
            await self._cleanup()
    
    def _clean_bot_message(self, bot_message: str, user_messages: List[str]) -> str:
        """Clean bot message by removing user echoes and redundant content.
        
        Args:
            bot_message: Raw bot message content.
            user_messages: List of user messages to filter out.
            
        Returns:
            Cleaned bot message.
        """
        # Don't filter very short messages (1-2 words) as they might be legitimate bot responses
        if len(bot_message.strip().split()) <= 2:
            return bot_message.strip()
        
        lines = bot_message.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            # Skip if line is exactly a user message AND it's longer than 3 words
            is_user_echo = False
            for user_msg in user_messages:
                if line == user_msg.strip() and len(line.split()) > 3:
                    is_user_echo = True
                    break
            
            if not is_user_echo:
                # Skip lines that are just separators
                if line not in ['---', '***', '===', '...']:
                    cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)

    async def _wait_for_bot_connection(self, timeout: int = 30) -> bool:
        """Actively wait for bot_connect; queue message frames until connect.

        Any 'message' frames (TEXT/CHOICE/IMAGE etc.) arriving before bot_connect
        are buffered in self._pre_bot_messages so they can be processed in the first turn.
        """
        try:
            end_time = asyncio.get_event_loop().time() + timeout
            while asyncio.get_event_loop().time() < end_time:
                remaining = end_time - asyncio.get_event_loop().time()
                try:
                    raw = await asyncio.wait_for(self.websocket.recv(), timeout=min(5, remaining))
                except asyncio.TimeoutError:
                    continue
                try:
                    data = json.loads(raw)
                    json_data = data.get("json", {})
                    payload = json_data.get("payload", {})
                    if (json_data.get("type") == "action" and payload.get("type") == "bot_connect"):
                        logger.info("Bot connected successfully")
                        return True
                    if (json_data.get("type") == "action" and payload.get("type") in ["terminate_session", "direct_to_feedback"]):
                        logger.warning("Session termination during bot connect wait")
                        return False
                    # Buffer early bot messages
                    if json_data.get("type") == "message" and payload.get("sender_name") in ["Bot", "Cargy", "Assistant"]:
                        msg_type = payload.get("type", "TEXT")
                        if msg_type == "TEXT":
                            self._pre_bot_messages.append(payload.get("text", ""))
                        elif msg_type == "CHOICE":
                            choices = payload.get("choices", [])
                            choice_text = payload.get("text", "")
                            options = ", ".join([c.get("text", "") for c in choices])
                            self._pre_bot_messages.append(f"{choice_text}\nOptions: {options}")
                        elif msg_type == "IMAGE":
                            files = payload.get("files", [])
                            if files:
                                self._pre_bot_messages.append(f"[Image: {files[0].get('url','')}]")
                        elif msg_type == "DYNAMIC_CAROUSEL":
                            self._pre_bot_messages.append("[Carousel message]")
                except Exception:
                    logger.debug("Ignoring non-JSON or unrelated frame while waiting bot connect")
            logger.error("Timeout waiting for bot connection")
            return False
        except Exception as e:
            logger.error("Error in _wait_for_bot_connection: %s", e)
            return False

    async def _drain_post_connect_messages(self, max_time: float = 1.0) -> int:
        """After bot_connect, rapidly drain any immediately queued bot messages.

        Returns number of drained messages added to _pre_bot_messages (if not already queued).
        """
        if not self.websocket:
            return 0
        end_time = asyncio.get_event_loop().time() + max_time
        drained = 0
        while asyncio.get_event_loop().time() < end_time:
            remaining = end_time - asyncio.get_event_loop().time()
            try:
                raw = await asyncio.wait_for(self.websocket.recv(), timeout=min(0.05, remaining))
            except asyncio.TimeoutError:
                continue
            try:
                data = json.loads(raw)
                json_data = data.get("json", {})
                payload = json_data.get("payload", {})
                if json_data.get("type") == "message":
                    msg_type = payload.get("type", "TEXT")
                    if msg_type == "TEXT":
                        self._pre_bot_messages.append(payload.get("text", ""))
                    elif msg_type == "CHOICE":
                        choices = payload.get("choices", [])
                        choice_text = payload.get("text", "")
                        opts = ", ".join([c.get("text", "") for c in choices])
                        self._pre_bot_messages.append(f"{choice_text}\nOptions: {opts}")
                    elif msg_type == "IMAGE":
                        files = payload.get("files", [])
                        if files:
                            self._pre_bot_messages.append(f"[Image: {files[0].get('url','')}]")
                    elif msg_type == "DYNAMIC_CAROUSEL":
                        self._pre_bot_messages.append("[Carousel message]")
                    drained += 1
            except Exception:
                continue
        return drained
    
    async def _receive_message_enhanced(self) -> Optional[str]:
        """Enhanced message receiving with Palmate.ai format support.
        
        Returns:
            Bot message content or None.
        """
        try:
            timeout = self.config.chatbot_settings.get('websocket_timeout', 30)
            response = await asyncio.wait_for(self.websocket.recv(), timeout=timeout)
            
            try:
                data = json.loads(response)
                json_data = data.get("json", {})
                
                # Handle different message types
                if json_data.get("type") == "message":
                    payload = json_data.get("payload", {})
                    message_type = payload.get("type", "TEXT")
                    if message_type == "TEXT":
                        text_parts = [payload.get("text", "")]  # collect possible burst messages
                        burst_deadline = asyncio.get_event_loop().time() + 0.4
                        while True:
                            remaining = burst_deadline - asyncio.get_event_loop().time()
                            if remaining <= 0:
                                break
                            try:
                                next_raw = await asyncio.wait_for(self.websocket.recv(), timeout=remaining)
                                try:
                                    next_data = json.loads(next_raw)
                                    next_json = next_data.get("json", {})
                                    if (next_json.get("type") == "message" and
                                        next_json.get("payload", {}).get("type") == "TEXT"):
                                        text_parts.append(next_json.get("payload", {}).get("text", ""))
                                    else:
                                        logger.debug("Stopping burst drain on different message type")
                                        break
                                except Exception:
                                    break
                            except asyncio.TimeoutError:
                                break
                        return "\n".join([t for t in text_parts if t])
                    elif message_type == "CHOICE":
                        choices = payload.get("choices", [])
                        if choices:
                            choice_text = payload.get("text", "")
                            options = [choice.get("text", "") for choice in choices]
                            return f"{choice_text}\n\nOptions: {', '.join(options)}"
                    elif message_type == "IMAGE":
                        files = payload.get("files", [])
                        if files:
                            return f"[Image sent: {files[0].get('url', 'No URL')}]"
                    elif message_type == "DYNAMIC_CAROUSEL":
                        return "[Carousel with options sent]"
                
                # Handle pong messages (keep connection alive)
                elif json_data.get("type") == "pong":
                    logger.debug("Received pong")
                    return None
                
                # Handle session termination
                elif (json_data.get("type") == "action" and 
                      json_data.get("payload", {}).get("type") in ["terminate_session", "direct_to_feedback"]):
                    logger.info("Session terminated by bot")
                    return "SESSION_TERMINATED"
                
            except json.JSONDecodeError:
                # Try to handle as plain text
                logger.debug("Received non-JSON message: %s", response[:100])
                return response if isinstance(response, str) else None
            
            return None
            
        except asyncio.TimeoutError:
            logger.warning("Message receive timeout")
            return None
        except Exception as e:
            logger.error("Enhanced message receive error: %s", e)
            return None
    
    async def _prepare_websocket_url(self, url: str) -> str:
        """Convert HTTP URL to WebSocket URL or detect WebSocket endpoint.
        
        Args:
            url: Original URL.
            
        Returns:
            WebSocket URL.
        """
        if url.startswith('ws://') or url.startswith('wss://'):
            return url

        # Palmate override: map test.palmate.ai webchat URLs to test.palmate.net ws/customer endpoint
        try:
            parsed_override = urlparse(url)
            if 'test.palmate.ai' in parsed_override.netloc and 'webchat' in parsed_override.path:
                query_params = parse_qs(parsed_override.query)
                token = query_params.get('token', [None])[0]
                if token:
                    override_url = f"wss://test.palmate.net/ws/customer/?token={token}"
                    logger.info("Using Palmate override WebSocket URL: %s", override_url)
                    return override_url
        except Exception as e:
            logger.debug("Palmate override detection error: %s", e)
        
        # Parse HTTP URL
        parsed = urlparse(url)
        
        # Common WebSocket endpoint patterns
        ws_patterns = [
            '/ws',
            '/websocket',
            '/socket.io',
            '/chat/ws',
            '/api/ws',
            '/api/customer/ws/',
            '/ws/customer',
            '/ws/customer/',
            '/live',
            '/stream'
        ]
        
        # Try HTTPS -> WSS
        if parsed.scheme == 'https':
            ws_scheme = 'wss'
        else:
            ws_scheme = 'ws'
        
        # Try common WebSocket paths
        for pattern in ws_patterns:
            ws_url = f"{ws_scheme}://{parsed.netloc}{pattern}"
            if parsed.query:
                ws_url += f"?{parsed.query}"
            
            logger.info("Trying WebSocket URL: %s", ws_url)
            if await self._test_websocket_connection(ws_url):
                return ws_url
        
        # Fallback: try to convert the existing path
        ws_url = f"{ws_scheme}://{parsed.netloc}{parsed.path}"
        if parsed.query:
            ws_url += f"?{parsed.query}"
        
        return ws_url
    
    async def _test_websocket_connection(self, ws_url: str, timeout: int = 5) -> bool:
        """Test if WebSocket URL is accessible.
        
        Args:
            ws_url: WebSocket URL to test.
            timeout: Connection timeout in seconds.
            
        Returns:
            True if connection successful.
        """
        try:
            async with websockets.connect(
                ws_url,
                open_timeout=timeout,
                close_timeout=5,
                ping_interval=None,
                ssl=ssl.create_default_context() if ws_url.startswith('wss') else None
            ) as websocket:
                # Send ping to test
                await websocket.ping()
                logger.info("WebSocket test successful: %s", ws_url)
                return True
        except Exception as e:
            logger.debug("WebSocket test failed for %s: %s", ws_url, e)
            return False
    
    async def _connect_websocket(self, ws_url: str) -> None:
        """Connect to WebSocket.
        
        Args:
            ws_url: WebSocket URL.
        """
        try:
            # Create SSL context for secure connections
            ssl_context = None
            if ws_url.startswith('wss://'):
                ssl_context = ssl.create_default_context()
                ssl_context.check_hostname = False
                ssl_context.verify_mode = ssl.CERT_NONE
            
            self.websocket = await websockets.connect(
                ws_url,
                ssl=ssl_context,
                ping_interval=20,
                ping_timeout=10,
                open_timeout=30,
                close_timeout=10,
                origin='https://test.palmate.ai',
                additional_headers={
                    'User-Agent': self.config.browser_settings.get('user_agent', 'Mozilla/5.0')
                }
            )
            
            logger.info("WebSocket connected successfully")
            
        except Exception as e:
            logger.error("WebSocket connection failed: %s", e)
            self.websocket = None
    
    async def _perform_handshake(self) -> None:
        """Perform initial handshake with WebSocket server."""
        try:
            # Common handshake patterns
            handshake_messages = [
                '{"type":"connection","data":"hello"}',
                '{"event":"connect","data":{}}',
                '{"action":"join","room":"chat"}',
                'CONNECT'
            ]
            
            for handshake in handshake_messages:
                try:
                    await self.websocket.send(handshake)
                    await asyncio.sleep(0.5)
                    
                    # Try to receive response
                    try:
                        response = await asyncio.wait_for(self.websocket.recv(), timeout=2)
                        logger.info("Handshake response: %s", response)
                        break
                    except asyncio.TimeoutError:
                        continue
                        
                except Exception as e:
                    logger.debug("Handshake attempt failed: %s", e)
                    continue
            
            logger.info("Handshake completed")
            
        except Exception as e:
            logger.warning("Handshake failed, proceeding anyway: %s", e)
    
    async def _send_message(self, message: str) -> bool:
        """Send message via WebSocket.
        
        Args:
            message: Message to send.
            
        Returns:
            True if message sent successfully.
        """
        if not self.websocket:
            logger.error("No WebSocket connection")
            return False
        
        try:
            # Try different message formats
            message_formats = [
                # JSON formats
                json.dumps({"message": message}),
                json.dumps({"text": message}),
                json.dumps({"content": message}),
                json.dumps({"data": message}),
                json.dumps({"type": "message", "text": message}),
                json.dumps({"action": "send", "message": message}),
                # Plain text
                message
            ]
            
            for msg_format in message_formats:
                try:
                    await self.websocket.send(msg_format)
                    logger.info("Message sent: %s", message)
                    return True
                except Exception as e:
                    logger.debug("Message format failed: %s", e)
                    continue
            
            logger.error("All message formats failed")
            return False
            
        except Exception as e:
            logger.error("WebSocket send error: %s", e)
            return False
    
    async def _receive_message(self, timeout: int = 10) -> Optional[str]:
        """Receive message from WebSocket.
        
        Args:
            timeout: Receive timeout in seconds.
            
        Returns:
            Received message or None.
        """
        if not self.websocket:
            logger.error("No WebSocket connection")
            return None
        
        try:
            # Wait for message with timeout
            raw_message = await asyncio.wait_for(self.websocket.recv(), timeout=timeout)
            
            # Try to parse as JSON
            try:
                parsed = json.loads(raw_message)
                
                # Extract message from common JSON structures
                message_fields = ['message', 'text', 'content', 'data', 'response', 'reply']
                
                for field in message_fields:
                    if field in parsed and parsed[field]:
                        logger.info("Received message via JSON: %s", parsed[field])
                        return str(parsed[field])
                
                # If no field matches, return the JSON as string
                logger.info("Received raw JSON: %s", raw_message)
                return raw_message
                
            except json.JSONDecodeError:
                # Treat as plain text
                logger.info("Received plain text: %s", raw_message)
                return raw_message
                
        except asyncio.TimeoutError:
            logger.warning("WebSocket receive timeout")
            return None
        except Exception as e:
            logger.error("WebSocket receive error: %s", e)
            return None
    
    async def _cleanup(self) -> None:
        """Clean up WebSocket connection."""
        try:
            if self.websocket:
                await self.websocket.close()
                logger.info("WebSocket connection closed")
        except Exception as e:
            logger.error("WebSocket cleanup error: %s", e)
    
    async def create_new_session(self, url: str) -> Optional[str]:
        """Create new session for Palmate.ai chatbot.
        
        Args:
            url: Target URL for creating session.
            
        Returns:
            Session token if successful, None otherwise.
        """
        try:
            # Extract domain for API call
            parsed_url = urlparse(url)
            base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
            api_url = f"{base_url}/api/customer/new-session/"
            
            # Check if URL has token parameter
            query_params = parse_qs(parsed_url.query)
            project_token = query_params.get('token', [None])[0]
            
            if not project_token:
                # Try to extract from common Palmate patterns
                if 'palmate.ai' in url:
                    project_token = "4bfd4824-a75c-4077-b1c5-96c62f434a81"  # Default test token
                else:
                    logger.warning("No project token found in URL")
                    return None
            
            payload = {
                "customer_info": {
                    "visitor_id": str(uuid.uuid4()),
                    "referrer": url,
                    "identifier": "",
                    "v": "R-chatbot-08-15_19:54:17"
                },
                "project_token": project_token
            }
            
            headers = {
                'accept': 'application/json, text/plain, */*',
                'accept-language': 'en-US,en;q=0.5',
                'cache-control': 'no-cache',
                'content-type': 'application/json',
                'origin': base_url,
                'user-agent': self.config.browser_settings.get('user_agent', 
                    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
            }
            
            response = requests.post(api_url, json=payload, headers=headers, timeout=10)
            
            if response.status_code == 200:
                session_token = response.json().get("session_token")
                logger.info("New session created with token: %s", session_token[:20] + "..." if session_token else "None")
                return session_token
            else:
                logger.error("Failed to create session: HTTP %d", response.status_code)
                return None
                
        except Exception as e:
            logger.error("Session creation error: %s", e)
            return None
    
    def create_login_message(self, token: str) -> Dict:
        """Create login WebSocket message.
        
        Args:
            token: Session token.
            
        Returns:
            Login message dictionary.
        """
        return {
            "type": "login",
            "subscribe_type": "all",
            "payload": {
                "token": token,
                "metadata": {
                    "title": "Chatbot Test",
                    "timezone": "Europe/Istanbul",
                    "href": f"https://app.palmate.ai/webchat/?token={token}&mode=inline",
                    "referrer": "https://app.palmate.ai/",
                    "uuid": str(uuid.uuid4())
                }
            },
            "query_options": {
                "v": "R-chatbot-08-15_19:54:17"
            }
        }
    
    def create_text_message(self, text: str) -> Dict:
        """Create text WebSocket message.
        
        Args:
            text: Message text.
            
        Returns:
            Text message dictionary.
        """
        return {
            "type": "message",
            "payload": {
                "type": "TEXT",
                "format": "plain",
                "ack_id": str(uuid.uuid4()),
                "files": [],
                "text": text,
                "attachments": []
            }
        }
    
    def create_button_action(self, button_value: str) -> Dict:
        """Create button action WebSocket message.
        
        Args:
            button_value: Button value to send.
            
        Returns:
            Button action message dictionary.
        """
        return {
            "type": "action",
            "payload": {
                "ack_id": str(uuid.uuid4()),
                "type": "button_select",
                "payload": {
                    "value": button_value
                }
            }
        }
    
    async def ping_websocket(self) -> None:
        """Send periodic ping to keep connection alive."""
        try:
            while self.websocket:
                closed_attr = getattr(self.websocket, 'closed', None)
                if closed_attr is True:
                    break
                # If attribute missing, fall back to 'state'
                state = getattr(self.websocket, 'state', None)
                if state and str(state).lower() == 'closed':
                    break
                ping_message = {"type": "ping"}
                try:
                    await self.websocket.send(json.dumps(ping_message))
                except Exception as send_err:
                    logger.debug("Ping send failed, breaking: %s", send_err)
                    break
                await asyncio.sleep(20)
        except Exception as e:
            logger.error("Ping error: %s", e)

    async def _send_palmate_message(self, message: str) -> bool:
        """Send a Palmate formatted user text message via existing websocket."""
        if not self.websocket:
            return False
        try:
            payload = self.create_text_message(message)
            await self.websocket.send(json.dumps(payload))
            logger.info("Message sent: %s", message)
            return True
        except Exception as e:
            logger.error("Palmate message send error: %s", e)
            return False


# Backward compatibility
AIChatbotSimulator = WebSocketChatbotSimulator
ChatbotSimulator = WebSocketChatbotSimulator
