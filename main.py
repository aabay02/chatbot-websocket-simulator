"""
Main entry point for Chatbot Conversation Simulator.
"""

import argparse
import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from src.conversation_analyzer import ConversationAnalyzer
from src.config import Config
from src.websocket_simulator import WebSocketChatbotSimulator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('chatbot_simulation.log', encoding='utf-8')
    ]
)

logger = logging.getLogger(__name__)


def load_scenarios() -> Dict[str, Dict]:
    """Load test scenarios from JSON file.
    
    Returns:
        Dictionary of scenarios with scenario ID as key.
    """
    try:
        scenarios_file = Path('scenarios.json')
        if not scenarios_file.exists():
            logger.warning("scenarios.json not found. Creating default scenario.")
            return {
                'default': {
                    'id': 'default',
                    'name': 'Default Test Scenario', 
                    'description': 'Basic chatbot functionality test',
                    'initial_message': 'Hello, I need help',
                    'expected_outcome': 'Successful conversation with helpful responses',
                    'max_turns': 10
                }
            }
        
        with open(scenarios_file, 'r', encoding='utf-8') as f:
            scenarios_data = json.load(f)
        
        # Convert list to dict if needed
        if isinstance(scenarios_data, list):
            scenarios = {scenario['id']: scenario for scenario in scenarios_data}
        else:
            scenarios = scenarios_data.get('scenarios', scenarios_data)
        
        logger.info("Loaded %d scenarios from %s", len(scenarios), scenarios_file)
        return scenarios
        
    except Exception as e:
        logger.error("Error loading scenarios: %s", e)
        return {}


async def run_single_scenario(config: Config, gemini_api_key: str, scenario: Dict, url: str) -> Dict:
    """Run a single conversation scenario.
    
    Args:
        config: Configuration object.
        gemini_api_key: API key for Gemini AI service.
        scenario: Scenario dictionary containing test parameters.
        url: Target URL for chatbot testing.
        
    Returns:
        Dictionary containing simulation results.
    """
    logger.info("Starting scenario: %s", scenario['name'])
    logger.info("Target URL: %s", url)
    
    # Initialize WebSocket simulator
    simulator = WebSocketChatbotSimulator(config, gemini_api_key)
    
    # Run simulation
    conversation_result = await simulator.simulate_conversation(scenario, url)
    
    if conversation_result['success']:
        # Convert messages to standardized format (like Python code example)
        conversation_messages = []
        if conversation_result.get('messages'):
            for msg in conversation_result['messages']:
                formatted_msg = {
                    "MESSAGE ID": msg['id'],
                    "MESSAGE CONTENT": msg['content'],
                    "MESSAGE DATE": msg['timestamp'],
                    "MESSAGE TYPE": "TEXT",
                    "SEND BY": "CLIENT" if msg['sender'] == 'user' else "BOT",
                    "CONVERSATION ID": scenario['id'],
                    "COMMAND TYPE": None,
                    "COMMAND PAYLOAD": None
                }
                conversation_messages.append(formatted_msg)
        
        # Analyze conversation
        analyzer = ConversationAnalyzer(gemini_api_key)
        
        analysis_result = await analyzer.analyze_conversation(
            conversation_result['messages'],
            scenario
        )
        
        # Prepare final result with standardized format
        result = {
            'scenario_id': scenario['id'],
            'scenario_name': scenario['name'],
            'url': url,
            'timestamp': datetime.now().isoformat(),
            'success': True,
            'conversation': conversation_messages,  # Standardized format
            'analysis': analysis_result,
            'metadata': {
                'total_messages': len(conversation_messages),
                'scenario_completed': conversation_result.get('scenario_completed', False),
                'connection_type': conversation_result.get('connection_type', 'websocket')
            }
        }
        
        # Save results
        output_dir = Path(config.output_settings['conversations_dir'])
        output_dir.mkdir(exist_ok=True)
        
        filename = f"{scenario['id']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        output_file = output_dir / filename
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        logger.info("Scenario completed: %s -> %s", scenario['name'], output_file)
        return result
    else:
        error_msg = conversation_result.get('error', 'Unknown error')
        logger.error("Scenario failed: %s - %s", scenario['name'], error_msg)
        return {
            'scenario_id': scenario['id'],
            'scenario_name': scenario['name'],
            'url': url,
            'timestamp': datetime.now().isoformat(),
            'success': False,
            'error': error_msg
        }


async def run_all_scenarios(config: Config, gemini_api_key: str, scenarios: Dict[str, Dict], url: str) -> Dict:
    """Run all conversation scenarios.
    
    Args:
        config: Configuration object.
        gemini_api_key: API key for Gemini AI service.
        scenarios: Dictionary of scenarios.
        url: Target URL for chatbot testing.
        
    Returns:
        Dictionary containing summary of all results.
    """
    results = []
    
    logger.info("Starting batch execution of %d scenarios on %s", len(scenarios), url)
    
    for scenario_id, scenario in scenarios.items():
        try:
            result = await run_single_scenario(config, gemini_api_key, scenario, url)
            results.append(result)
        except Exception as e:
            logger.error("Scenario error %s: %s", scenario_id, e)
            results.append({
                'scenario_id': scenario_id,
                'scenario_name': scenario['name'],
                'url': url,
                'timestamp': datetime.now().isoformat(),
                'success': False,
                'error': str(e)
            })
    
    # Create summary report
    summary = {
        'timestamp': datetime.now().isoformat(),
        'url': url,
        'total_scenarios': len(scenarios),
        'successful_scenarios': len([r for r in results if r['success']]),
        'failed_scenarios': len([r for r in results if not r['success']]),
        'results': results
    }
    
    # Save summary report
    output_dir = Path(config.output_settings['reports_dir'])
    output_dir.mkdir(exist_ok=True)
    
    summary_file = output_dir / f"batch_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    
    logger.info("Batch execution completed: %d/%d scenarios successful", 
               summary['successful_scenarios'], summary['total_scenarios'])
    logger.info("Summary report saved: %s", summary_file)
    
    return summary


def main():
    """Main function for chatbot conversation simulation."""
    parser = argparse.ArgumentParser(description="Chatbot Conversation Simulator")
    parser.add_argument("--url", "-u", type=str, required=True, 
                       help="URL of the chatbot to test")
    parser.add_argument("--scenario", "-s", type=str, 
                       help="Scenario name to run")
    parser.add_argument("--all", "-a", action="store_true", 
                       help="Run all scenarios")
    parser.add_argument("--gemini-key", type=str, 
                       help="Gemini API key (or set GEMINI_API_KEY env var)")
    parser.add_argument("--debug", action="store_true", 
                       help="Enable debug logging")
    
    args = parser.parse_args()
    
    # Configure logging level based on debug flag
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Debug logging enabled")
    
    # Get API key
    api_key = args.gemini_key or os.getenv('GEMINI_API_KEY')
    if not api_key:
        logger.error("Gemini API key required. Use --gemini-key or set GEMINI_API_KEY environment variable.")
        sys.exit(1)
    
    # Validate URL
    if not args.url.startswith(('http://', 'https://', 'ws://', 'wss://')):
        logger.error("Invalid URL. Must start with http://, https://, ws://, or wss://")
        sys.exit(1)
    
    # Load configuration
    config = Config()
    
    # Load scenarios
    scenarios = load_scenarios()
    if not scenarios:
        logger.error("No scenarios available")
        sys.exit(1)
    
    if args.all:
        # Run all scenarios
        logger.info("Running all scenarios on URL: %s", args.url)
        asyncio.run(run_all_scenarios(config, api_key, scenarios, args.url))
    elif args.scenario:
        # Run specific scenario
        if args.scenario not in scenarios:
            logger.error("Scenario '%s' not found. Available scenarios: %s", 
                        args.scenario, list(scenarios.keys()))
            sys.exit(1)
        
        logger.info("Running scenario '%s' on URL: %s", args.scenario, args.url)
        asyncio.run(run_single_scenario(config, api_key, scenarios[args.scenario], args.url))
    else:
        # Run first available scenario as default
        first_scenario = next(iter(scenarios.values()))
        logger.info("No scenario specified. Running default scenario: %s on URL: %s", 
                   first_scenario['name'], args.url)
        asyncio.run(run_single_scenario(config, api_key, first_scenario, args.url))


if __name__ == "__main__":
    main()
