"""Conversation analysis module - AI-powered conversation quality evaluation."""

import asyncio
import json
import logging
from typing import Any, Dict, List

import google.generativeai as genai

logger = logging.getLogger(__name__)


class ConversationAnalyzer:
    """Conversation analysis class."""
    
    def __init__(self, api_key: str):
        """Initialize conversation analyzer."""
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
    
    async def analyze_conversation(self, messages: List[Dict], scenario: Dict) -> Dict:
        """Analyze conversation quality and effectiveness."""
        logger.info("Starting conversation analysis...")
        
        try:
            conversation_text = self._format_messages(messages)
            analysis_prompt = self._create_analysis_prompt(conversation_text, scenario)
            
            response = await asyncio.to_thread(self.model.generate_content, analysis_prompt)
            analysis_result = self._parse_analysis_response(response.text)
            metrics = self._calculate_metrics(messages, scenario)
            analysis_result['metrics'] = metrics
            
            logger.info("Conversation analysis completed")
            return analysis_result
            
        except Exception as e:
            logger.error("Conversation analysis error: %s", e)
            return self._create_error_analysis(str(e))
    
    def _format_messages(self, messages: List[Dict]) -> str:
        """Format messages for analysis."""
        formatted = "CONVERSATION HISTORY:\n\n"
        
        for msg in messages:
            sender_name = "USER" if msg['sender'] == 'user' else "CHATBOT"
            timestamp = msg['timestamp']
            content = msg['content']
            
            formatted += f"[{timestamp}] {sender_name}: {content}\n"
        
        return formatted
    
    def _create_analysis_prompt(self, conversation_text: str, scenario: Dict) -> str:
        """Create analysis prompt for AI."""
        max_turns = scenario.get('max_turns', 10)
        return f"""CHATBOT CONVERSATION ANALYSIS

You are analyzing a chatbot conversation. Detect the language used in the conversation automatically and provide your analysis in the same language.

SCENARIO INFORMATION:
- Scenario Name: {scenario['name']}
- Description: {scenario['description']}
- Expected Outcome: {scenario['expected_outcome']}
- Maximum Turns: {max_turns}

{conversation_text}

EVALUATION CRITERIA:
1. Goal Achievement: How well did the chatbot help user reach their objective?
2. Response Quality: How useful and appropriate were the bot's responses?
3. Conversation Flow: How natural and smooth was the conversation?
4. Problem Solving: How effectively was the user's problem resolved?
5. User Experience: What was the overall user experience like?
6. Efficiency: How quickly and effectively was the solution reached?

INSTRUCTIONS:
- Automatically detect the language of the conversation (Turkish or English)
- Provide your analysis in the same language as the conversation
- Rate each criterion from 0-10 (10 being the best)
- Respond only in JSON format
- If conversation is in Turkish, use Turkish field names and responses
- If conversation is in English, use English field names and responses

JSON OUTPUT FORMAT:
For Turkish conversations, use Turkish keys like "genel_degerlendirme", "hedef_basarimi", etc.
For English conversations, use English keys like "overall_assessment", "goal_achievement", etc.
"""
    
    def _parse_analysis_response(self, response_text: str) -> Dict:
        """Parse AI analysis response."""
        try:
            response_text = response_text.strip()
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            
            analysis = json.loads(response_text.strip())
            return analysis
            
        except json.JSONDecodeError as e:
            logger.error("Failed to parse AI analysis response: %s", e)
            return self._create_error_analysis("Failed to parse AI response")
    
    def _calculate_metrics(self, messages: List[Dict], scenario: Dict) -> Dict:
        """Calculate additional metrics."""
        user_messages = [msg for msg in messages if msg['sender'] == 'user']
        bot_messages = [msg for msg in messages if msg['sender'] == 'bot']
        
        total_messages = len(messages)
        max_turns = scenario.get('max_turns', 10)
        
        avg_user_length = (sum(len(msg['content']) for msg in user_messages) / 
                          max(len(user_messages), 1))
        avg_bot_length = (sum(len(msg['content']) for msg in bot_messages) / 
                         max(len(bot_messages), 1))
        
        return {
            "total_message_count": total_messages,
            "user_message_count": len(user_messages),
            "bot_message_count": len(bot_messages),
            "average_user_message_length": round(avg_user_length, 2),
            "average_bot_message_length": round(avg_bot_length, 2),
        }
    
    def _create_error_analysis(self, error_msg: str) -> Dict:
        """Create error analysis for failure cases."""
        return {
            "overall_assessment": {
                "total_score": -1,
                "success_status": "ERROR",
                "confidence_level": "LOW",
                "summary": f"Analysis error: {error_msg}"
            },
            "error": error_msg
        }
