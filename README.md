# Jarvis - Multimodal Computer Use Agent

Built by **SpiritOfKedar**

A production-ready Python agent that uses GPT-4o Vision to autonomously navigate websites and complete complex tasks like shopping on Amazon, filling forms, and extracting information.

## Features

- **Hybrid Vision + DOM Architecture**: Combines screenshot analysis with accessibility tree parsing for accurate element targeting
- **Coordinate Grid Overlay**: 100px red grid overlay helps the LLM precisely identify click coordinates
- **Streamlit Dashboard**: Real-time visualization of agent thoughts, actions, and browser state
- **Robust Action Parsing**: Handles malformed LLM responses gracefully with retry logic
- **Complex Task Support**: Designed for multi-step workflows like e-commerce transactions

## Architecture

```
User Goal
    |
    v
Agent Core (GPT-4o) <---> Browser Manager (Playwright)
    |                           |
    v                           v
Vision Utils              Accessibility Tree
(Grid Overlay)            (Semantic DOM)
    |                           |
    +--------> LLM Input <------+
```

The agent operates in a loop:
1. Capture screenshot from Playwright
2. Extract accessibility tree (much smaller than raw HTML)
3. Overlay coordinate grid on screenshot
4. Send both to GPT-4o with conversation history
5. Parse JSON action response
6. Execute action in browser
7. Repeat until task is complete

## Project Structure

```
jarvis/
├── requirements.txt      # Python dependencies
├── .env.example          # Environment variable template
├── vision_utils.py       # Grid overlay and image processing
├── browser_manager.py    # Playwright wrapper with a11y extraction
├── agent_core.py         # LLM integration and action loop
└── app.py                # Streamlit dashboard
```

## Installation

### Prerequisites

- Python 3.10 or higher
- OpenAI API key with GPT-4o access

### Setup

1. Clone the repository:
```bash
cd jarvis
```

2. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Install Playwright browsers:
```bash
python -m playwright install chromium
```

5. Configure environment variables:
```bash
cp .env.example .env
# Edit .env and add your OpenAI API key
```

## Usage

### Running the Dashboard

```bash
streamlit run app.py
```

This opens a web interface with:
- Left panel: Live browser screenshot with coordinate grid
- Right panel: Agent thoughts, current action, and step history
- Sidebar: Browser controls and configuration

### Basic Workflow

1. Click "Start Browser" in the sidebar
2. Enter your goal in the text area (e.g., "Go to Amazon and search for wireless headphones")
3. Click "Run Agent"
4. Watch the agent reason and act in real-time

### Example Goals

| Task Type | Example |
|-----------|---------|
| Search | Go to Google and search for Python tutorials |
| Shopping | Go to Amazon, search for mechanical keyboard, add first result to cart |
| Navigation | Go to Wikipedia and find the article about machine learning |
| Form Interaction | Go to github.com and click the Sign Up button |

## Configuration

### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| OPENAI_API_KEY | Yes | Your OpenAI API key |

### Dashboard Settings

- **Maximum Steps**: Limit on agent actions before stopping (default: 20)
- **Headless Mode**: Run browser without visible window
- **Starting URL**: Initial page to load when browser starts

## Technical Details

### Why Accessibility Tree Instead of Raw HTML?

The accessibility tree provides:
- 10-50x smaller token usage compared to raw HTML
- Semantic structure designed for screen readers
- Only interactive and visible elements
- Element roles, names, and states

### Why Coordinate Grid Overlay?

LLMs struggle with pixel-level coordinate estimation. The red grid:
- Provides explicit spatial reference points every 100 pixels
- Labels intersections with (x,y) coordinates
- Significantly improves click accuracy on complex UIs

### Action Types

| Action | Parameters | Description |
|--------|------------|-------------|
| click | x, y | Click at pixel coordinates |
| type | text, press_enter | Type into focused element |
| scroll | direction | Scroll up or down |
| go_to | url | Navigate to URL |
| press_key | key | Press keyboard key |
| wait | - | Wait for page load |
| done | result | Task complete |

## Troubleshooting

### Browser fails to start

Ensure Playwright browsers are installed:
```bash
python -m playwright install chromium
```

### API key not found

Verify your .env file exists and contains:
```
OPENAI_API_KEY=your_key_here
```

### Agent keeps clicking wrong elements

- Try scrolling to make the target element more visible
- Check if popups or overlays are blocking the element
- Increase viewport size in browser_manager.py

## Limitations

- Requires GPT-4o (vision capability needed)
- May struggle with CAPTCHAs and bot detection
- Dynamic content and animations can cause timing issues
- Single browser tab only

## License

MIT License
