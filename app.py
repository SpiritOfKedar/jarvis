import asyncio
import os
from io import BytesIO

import streamlit as st
from dotenv import load_dotenv
from PIL import Image

from browser_manager import BrowserManager
from agent_core import AgentCore, AgentAction
from vision_utils import overlay_grid

load_dotenv()

st.set_page_config(
    page_title="🤖 Jarvis - Browser Agent",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }
    .thought-box {
        background-color: #1e1e2e;
        border-left: 4px solid #667eea;
        padding: 1rem;
        border-radius: 0 8px 8px 0;
        margin: 0.5rem 0;
    }
    .action-badge {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: 20px;
        font-weight: bold;
        margin: 0.25rem;
    }
    .action-click { background-color: #f59e0b; color: black; }
    .action-type { background-color: #10b981; color: white; }
    .action-scroll { background-color: #3b82f6; color: white; }
    .action-done { background-color: #8b5cf6; color: white; }
    .step-container {
        background-color: #2d2d3a;
        border-radius: 8px;
        padding: 1rem;
        margin: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)


def init_session_state():
    if "browser_manager" not in st.session_state:
        st.session_state.browser_manager = None
    if "agent" not in st.session_state:
        st.session_state.agent = None
    if "is_running" not in st.session_state:
        st.session_state.is_running = False
    if "steps_history" not in st.session_state:
        st.session_state.steps_history = []
    if "current_screenshot" not in st.session_state:
        st.session_state.current_screenshot = None
    if "current_action" not in st.session_state:
        st.session_state.current_action = None
    if "task_result" not in st.session_state:
        st.session_state.task_result = None
    if "error_message" not in st.session_state:
        st.session_state.error_message = None

init_session_state()


def get_action_badge(action_type: str) -> str:
    colors = {
        "click": ("#f59e0b", "black"),
        "type": ("#10b981", "white"),
        "scroll": ("#3b82f6", "white"),
        "go_to": ("#06b6d4", "white"),
        "press_key": ("#ec4899", "white"),
        "wait": ("#6b7280", "white"),
        "done": ("#8b5cf6", "white"),
    }
    bg, fg = colors.get(action_type, ("#6b7280", "white"))
    return f'<span style="background-color:{bg};color:{fg};padding:0.25rem 0.75rem;border-radius:20px;font-weight:bold;">{action_type.upper()}</span>'


async def initialize_browser():
    if st.session_state.browser_manager is None:
        browser = BrowserManager()
        await browser.start(headless=False)
        st.session_state.browser_manager = browser
        return browser
    return st.session_state.browser_manager


async def initialize_agent():
    if st.session_state.agent is None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables!")
        agent = AgentCore(api_key=api_key)
        st.session_state.agent = agent
        return agent
    return st.session_state.agent


async def run_single_step(goal: str):
    browser = st.session_state.browser_manager
    agent = st.session_state.agent
    
    if browser is None or agent is None:
        return None, None, "Browser or agent not initialized"
    
    try:
        state = await browser.get_state()
        gridded = overlay_grid(state.screenshot)
        
        if agent.goal != goal:
            agent.set_goal(goal)
            
        action = agent.run_step(state)
        
        return gridded, action, None
        
    except Exception as e:
        return None, None, str(e)


async def execute_action(action: AgentAction):
    browser = st.session_state.browser_manager
    
    if browser is None:
        return "Browser not initialized"
    
    try:
        if action.action == "click":
            x = action.params.get("x", 0)
            y = action.params.get("y", 0)
            await browser.click_at(x, y)
            return f"Clicked at ({x}, {y})"
            
        elif action.action == "type":
            text = action.params.get("text", "")
            press_enter = action.params.get("press_enter", False)
            await browser.type_text(text, press_enter=press_enter)
            return f"Typed: '{text}'" + (" + Enter" if press_enter else "")
            
        elif action.action == "scroll":
            direction = action.params.get("direction", "down")
            await browser.scroll(direction)
            return f"Scrolled {direction}"
            
        elif action.action == "go_to":
            url = action.params.get("url", "")
            await browser.go_to(url)
            return f"Navigated to {url}"
            
        elif action.action == "press_key":
            key = action.params.get("key", "Enter")
            await browser.press_key(key)
            return f"Pressed {key}"
            
        elif action.action == "wait":
            await asyncio.sleep(2)
            return "Waited for page load"
            
        elif action.action == "done":
            return action.params.get("result", "Task completed")
            
        return "Unknown action"
        
    except Exception as e:
        return f"Error executing action: {str(e)}"


async def run_agent_loop_ui(goal: str, max_steps: int, step_placeholder, screenshot_placeholder, status_placeholder):
    try:
        browser = await initialize_browser()
        agent = await initialize_agent()
        
        agent.set_goal(goal)
        st.session_state.steps_history = []
        st.session_state.is_running = True
        
        for step_num in range(1, max_steps + 1):
            if not st.session_state.is_running:
                status_placeholder.warning("⏹️ Agent stopped by user")
                break
                
            status_placeholder.info(f"🔄 Step {step_num}/{max_steps} - Analyzing page...")
            
            gridded, action, error = await run_single_step(goal)
            
            if error:
                status_placeholder.error(f"❌ Error: {error}")
                break
                
            if gridded:
                img = Image.open(BytesIO(gridded))
                screenshot_placeholder.image(img, caption=f"Step {step_num} - Browser View with Grid", use_container_width=True)
                st.session_state.current_screenshot = gridded
                
            st.session_state.current_action = action
            
            step_info = {
                "step": step_num,
                "thought": action.thought,
                "action": action.action,
                "params": action.params
            }
            st.session_state.steps_history.append(step_info)
            
            with step_placeholder.container():
                st.markdown(f"### Step {step_num}")
                st.markdown(f"**Thought:** {action.thought}")
                st.markdown(f"**Action:** {get_action_badge(action.action)}", unsafe_allow_html=True)
                st.json(action.params)
            
            if action.action == "done":
                result = action.params.get("result", "Task completed successfully!")
                status_placeholder.success(f"✅ {result}")
                st.session_state.task_result = result
                break
                
            status_placeholder.info(f"🔄 Executing: {action.action}...")
            exec_result = await execute_action(action)
            
            await asyncio.sleep(0.5)
            
        else:
            status_placeholder.warning(f"⚠️ Reached maximum steps ({max_steps})")
            
    except Exception as e:
        status_placeholder.error(f"❌ Error: {str(e)}")
        st.session_state.error_message = str(e)
        
    finally:
        st.session_state.is_running = False


async def cleanup_browser():
    if st.session_state.browser_manager:
        await st.session_state.browser_manager.close()
        st.session_state.browser_manager = None
        st.session_state.agent = None


def main():
    st.markdown('<p class="main-header">🤖 Jarvis - Multimodal Browser Agent</p>', unsafe_allow_html=True)
    st.markdown("*An AI agent that can navigate websites and complete tasks using vision + DOM understanding*")
    
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        api_key = os.getenv("OPENAI_API_KEY")
        if api_key:
            st.success("✅ OpenAI API Key loaded")
        else:
            st.error("❌ OPENAI_API_KEY not found in .env")
            st.info("Create a .env file with your API key")
            
        st.divider()
        
        max_steps = st.slider("Maximum Steps", 5, 50, 20, help="Maximum number of steps before stopping")
        headless = st.checkbox("Headless Mode", value=False, help="Run browser without visible window")
        
        st.divider()
        
        st.subheader("🌐 Browser Controls")
        
        start_url = st.text_input("Starting URL", value="https://www.google.com", help="URL to open when starting")
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🚀 Start Browser", use_container_width=True):
                async def start():
                    browser = await initialize_browser()
                    await browser.go_to(start_url)
                    st.session_state.error_message = None
                asyncio.run(start())
                st.rerun()
                
        with col2:
            if st.button("🛑 Close Browser", use_container_width=True):
                asyncio.run(cleanup_browser())
                st.session_state.steps_history = []
                st.session_state.current_screenshot = None
                st.rerun()
                
        st.divider()
        
        st.subheader("📜 Step History")
        for step_info in reversed(st.session_state.steps_history[-10:]):
            with st.expander(f"Step {step_info['step']}: {step_info['action'].upper()}", expanded=False):
                st.write(f"**Thought:** {step_info['thought'][:200]}...")
                st.json(step_info['params'])
    
    col_left, col_right = st.columns([3, 2])
    
    with col_left:
        st.subheader("👁️ The Eye - Browser View")
        screenshot_placeholder = st.empty()
        
        if st.session_state.current_screenshot:
            img = Image.open(BytesIO(st.session_state.current_screenshot))
            screenshot_placeholder.image(img, caption="Current View with Coordinate Grid", use_container_width=True)
        else:
            screenshot_placeholder.info("📷 Start the browser to see the view here")
            
    with col_right:
        st.subheader("🧠 The Brain - Agent Thinking")
        
        goal = st.text_area(
            "Enter your goal:",
            placeholder="Example: Go to Amazon, search for 'wireless headphones', and add the first result to cart",
            height=100
        )
        
        col_run, col_stop = st.columns(2)
        with col_run:
            run_button = st.button("▶️ Run Agent", use_container_width=True, type="primary", disabled=st.session_state.is_running)
        with col_stop:
            stop_button = st.button("⏹️ Stop", use_container_width=True, disabled=not st.session_state.is_running)
            
        if stop_button:
            st.session_state.is_running = False
            
        status_placeholder = st.empty()
        
        st.markdown("---")
        st.markdown("### Current Action")
        step_placeholder = st.empty()
        
        if st.session_state.current_action:
            action = st.session_state.current_action
            with step_placeholder.container():
                st.markdown(f"**Thought:** {action.thought}")
                st.markdown(f"**Action:** {get_action_badge(action.action)}", unsafe_allow_html=True)
                st.json(action.params)
        else:
            step_placeholder.info("🤔 Waiting for agent to start thinking...")
            
        if run_button and goal:
            if not api_key:
                st.error("Please set OPENAI_API_KEY in your .env file")
            elif st.session_state.browser_manager is None:
                st.warning("Please start the browser first using the sidebar button")
            else:
                asyncio.run(run_agent_loop_ui(
                    goal=goal,
                    max_steps=max_steps,
                    step_placeholder=step_placeholder,
                    screenshot_placeholder=screenshot_placeholder,
                    status_placeholder=status_placeholder
                ))
                st.rerun()
        elif run_button and not goal:
            st.warning("Please enter a goal for the agent")
            
    if st.session_state.error_message:
        st.error(f"Last Error: {st.session_state.error_message}")
        
    if st.session_state.task_result:
        st.success(f"🎉 Task Result: {st.session_state.task_result}")
        

if __name__ == "__main__":
    main()
