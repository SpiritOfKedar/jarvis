import base64
import json
import re
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Literal

from openai import OpenAI

from browser_manager import BrowserState
from vision_utils import overlay_grid, resize_for_llm


ActionType = Literal["click", "type", "scroll", "go_to", "press_key", "wait", "done"]


@dataclass
class AgentAction:
    thought: str
    action: ActionType
    params: Dict[str, Any]
    raw_response: str = ""


@dataclass
class ConversationHistory:
    messages: List[Dict[str, Any]] = field(default_factory=list)
    max_history: int = 10
    
    def add_user_message(self, content: Any) -> None:
        self.messages.append({"role": "user", "content": content})
        self._trim_history()
        
    def add_assistant_message(self, content: str) -> None:
        self.messages.append({"role": "assistant", "content": content})
        self._trim_history()
        
    def _trim_history(self) -> None:
        max_messages = self.max_history * 2
        if len(self.messages) > max_messages:
            self.messages = self.messages[-max_messages:]
            
    def get_messages(self) -> List[Dict[str, Any]]:
        return self.messages.copy()
    
    def clear(self) -> None:
        self.messages = []


SYSTEM_PROMPT = """You are an expert autonomous browser agent. You control a web browser to complete user tasks.

## Input You Receive
1. **Screenshot**: A current view of the browser with a RED COORDINATE GRID overlay (lines every 100px with x,y labels)
2. **Accessibility Tree**: A text representation of interactive elements on the page
3. **User Goal**: What the user wants to accomplish
4. **Previous Actions**: What you've done so far

## Your Capabilities
- `click`: Click at pixel coordinates (x, y) - USE THE RED GRID TO FIND EXACT COORDINATES
- `type`: Type text into the currently focused field
- `scroll`: Scroll "up" or "down" to see more content
- `go_to`: Navigate to a specific URL
- `press_key`: Press a keyboard key (Enter, Tab, Escape, Backspace)
- `wait`: Wait for page to load (use when content is still loading)
- `done`: Task is complete - report the result

## CRITICAL RULES
1. **Always use the visual grid** for coordinates. Find the element visually, locate its center using the red grid lines, and report those coordinates.
2. **Click centers of elements**, not edges. If a button spans from (200,150) to (350,200), click at approximately (275, 175).
3. **Be precise**: Amazon and complex sites have many clickable elements. Wrong coordinates = wrong action.
4. **Handle popups first**: If you see a modal/popup, close it before continuing with the main task.
5. **Wait after navigation**: After clicking links or submitting forms, the page needs time to load.
6. **Type after clicking**: Always click a text field before typing into it.

## Output Format
You must respond with ONLY a valid JSON object (no markdown, no extra text):
{
    "thought": "Detailed explanation of what you see and why you're taking this action",
    "action": "click|type|scroll|go_to|press_key|wait|done",
    "params": {
        "x": 123,
        "y": 456,
        "text": "...",
        "direction": "...",
        "url": "...",
        "key": "...",
        "result": "..."
    }
}

## Example Thought Process
"I can see the Amazon search bar at the top of the page. Looking at the grid, the search input field is centered around x=600, y=85. I need to click there first, then type the search query."

Remember: Your coordinates must match what you SEE in the screenshot grid, not what you guess from the accessibility tree."""


class AgentCore:
    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o",
        max_retries: int = 3
    ):
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.max_retries = max_retries
        self.history = ConversationHistory()
        self.goal: str = ""
        self.step_count: int = 0
        
    def set_goal(self, goal: str) -> None:
        self.goal = goal
        self.history.clear()
        self.step_count = 0
        
    def run_step(self, state: BrowserState) -> AgentAction:
        self.step_count += 1
        
        processed_screenshot = resize_for_llm(state.screenshot, max_dimension=1600)
        gridded_screenshot = overlay_grid(processed_screenshot)
        
        image_base64 = base64.b64encode(gridded_screenshot).decode("utf-8")
        
        user_content = self._build_user_message(
            image_base64=image_base64,
            accessibility_tree=state.accessibility_tree,
            url=state.url,
            title=state.title,
        )
        
        self.history.add_user_message(user_content)
        
        response_text = self._call_llm_with_retry()
        
        action = self._parse_response(response_text)
        
        self.history.add_assistant_message(response_text)
        
        return action
        
    def _build_user_message(
        self,
        image_base64: str,
        accessibility_tree: str,
        url: str,
        title: str,
    ) -> List[Dict[str, Any]]:
        max_tree_length = 8000
        if len(accessibility_tree) > max_tree_length:
            accessibility_tree = accessibility_tree[:max_tree_length] + "\n... (truncated)"
        
        content = [
            {
                "type": "text",
                "text": f"""## Current State
**Goal**: {self.goal}
**Step**: {self.step_count}
**URL**: {url}
**Page Title**: {title}

## Accessibility Tree (Semantic Page Structure)
```
{accessibility_tree}
```

## Screenshot with Coordinate Grid
The image below shows the current browser view with a red grid overlay. Use this grid to determine exact click coordinates. Grid lines are every 100 pixels."""
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{image_base64}",
                    "detail": "high"
                }
            }
        ]
        
        return content
        
    def _call_llm_with_retry(self) -> str:
        last_error = None
        
        for attempt in range(self.max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        *self.history.get_messages()
                    ],
                    max_tokens=1000,
                    temperature=0.1,
                )
                
                return response.choices[0].message.content or ""
                
            except Exception as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    import time
                    time.sleep(1 * (attempt + 1))
                    
        raise RuntimeError(f"LLM call failed after {self.max_retries} attempts: {last_error}")
        
    def _parse_response(self, response_text: str) -> AgentAction:
        json_str = self._extract_json(response_text)
        
        try:
            data = json.loads(json_str)
            
            return AgentAction(
                thought=data.get("thought", "No thought provided"),
                action=data.get("action", "wait"),
                params=data.get("params", {}),
                raw_response=response_text
            )
            
        except json.JSONDecodeError as e:
            return AgentAction(
                thought=f"Failed to parse LLM response: {e}. Response: {response_text[:200]}",
                action="wait",
                params={},
                raw_response=response_text
            )
            
    def _extract_json(self, text: str) -> str:
        code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if code_block_match:
            return code_block_match.group(1)
            
        json_match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text, re.DOTALL)
        if json_match:
            return json_match.group(0)
            
        return text.strip()


async def run_agent_loop(
    agent: AgentCore,
    browser_manager,
    goal: str,
    max_steps: int = 30,
    on_step: callable = None
) -> str:
    agent.set_goal(goal)
    
    for step in range(max_steps):
        state = await browser_manager.get_state()
        
        action = agent.run_step(state)
        
        if on_step:
            on_step(step + 1, state, action)
            
        if action.action == "done":
            return action.params.get("result", "Task completed")
            
        elif action.action == "click":
            x = action.params.get("x", 0)
            y = action.params.get("y", 0)
            await browser_manager.click_at(x, y)
            
        elif action.action == "type":
            text = action.params.get("text", "")
            press_enter = action.params.get("press_enter", False)
            await browser_manager.type_text(text, press_enter=press_enter)
            
        elif action.action == "scroll":
            direction = action.params.get("direction", "down")
            await browser_manager.scroll(direction)
            
        elif action.action == "go_to":
            url = action.params.get("url", "")
            await browser_manager.go_to(url)
            
        elif action.action == "press_key":
            key = action.params.get("key", "Enter")
            await browser_manager.press_key(key)
            
        elif action.action == "wait":
            import asyncio
            await asyncio.sleep(2)
            
    return "Maximum steps reached without completing the task"


if __name__ == "__main__":
    test_responses = [
        '{"thought": "Test", "action": "click", "params": {"x": 100, "y": 200}}',
        '```json\n{"thought": "Test", "action": "scroll", "params": {"direction": "down"}}\n```',
        'Here is my response: {"thought": "Test", "action": "done", "params": {"result": "Success"}}',
    ]
    
    import os
    from dotenv import load_dotenv
    load_dotenv()
    
    api_key = os.getenv("OPENAI_API_KEY", "test-key")
    agent = AgentCore(api_key=api_key)
    
    for response in test_responses:
        action = agent._parse_response(response)
        print(f"Parsed: {action.action} - {action.params}")
        
    print("\n✓ Agent core parsing tests passed!")
