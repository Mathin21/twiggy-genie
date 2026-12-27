import threading
from concurrent.futures import Future
import asyncio

import threading
from concurrent.futures import Future
import asyncio
import os
import sys
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Add project root before importing agent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env", override=True)

from agent.clarification import needs_clarification
from agent.genie import run_genie, call_mcp_tool

COMMERCE_API_URL = os.getenv(
    "COMMERCE_API_URL",
    "http://127.0.0.1:8000",
)

st.set_page_config(
    page_title="Twiggy Genie",
    page_icon="🍽️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# Helper functions for asynchronous operations and MCP tool execution
@st.cache_resource
def get_async_runtime():
    """Create one persistent event loop for MCP operations."""

    loop = asyncio.new_event_loop()

    def run_loop():
        asyncio.set_event_loop(loop)
        loop.run_forever()

    thread = threading.Thread(
        target=run_loop,
        daemon=True,
        name="twiggy-mcp-event-loop",
    )

    thread.start()

    return loop


def run_async(coroutine):
    """Execute async MCP operations on the persistent event loop."""

    loop = get_async_runtime()

    future = asyncio.run_coroutine_threadsafe(
        coroutine,
        loop,
    )

    return future.result(timeout=120)


def call_tool(name: str, arguments: dict | None = None):
    """
    Execute an authenticated MCP tool.
    """

    token = st.session_state.get("token")

    if not token:
        raise RuntimeError(
            "Please start an ordering session first."
        )

    return run_async(
        call_mcp_tool(
            token=token,
            name=name,
            arguments=arguments or {},
        )
    )


def record_tool(
    name: str,
    arguments: dict,
    result,
):
    """
    Store MCP tool activity for display in Streamlit.
    """

    safe_arguments = dict(arguments or {})

    if "confirmation_id" in safe_arguments:
        safe_arguments["confirmation_id"] = "[redacted]"

    safe_result = result

    if isinstance(result, dict):
        safe_result = dict(result)

        if "confirmation_id" in safe_result:
            safe_result["confirmation_id"] = "[redacted]"

    st.session_state.tool_calls.append({
        "tool": name,
        "arguments": safe_arguments,
        "result": safe_result,
    })


def create_test_user(profile):
    """
    Create an evaluation user using the Commerce API.

    This is for local development only.
    Production users must register and log in normally.
    """

    response = httpx.post(
        f"{COMMERCE_API_URL}/api/eval/token",
        json=profile,
        timeout=20.0,
    )

    response.raise_for_status()

    data = response.json()

    return data["token"]


def initialize_session():
    """Initialize Streamlit session state."""

    defaults = {
        "token": None,
        "messages": [],
        "tool_calls": [],
        "pending_preview": None,
        "profile": None,
        "cart": None,
        "last_order": None,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def execute_tool(name, arguments=None):
    """Execute an authenticated MCP tool."""

    token = st.session_state.token

    if not token:
        raise RuntimeError(
            "Please start an ordering session first."
        )

    return run_async(
        call_mcp_tool(
            token=token,
            name=name,
            arguments=arguments or {},
        )
    )


def refresh_cart():
    """Retrieve the latest cart from the MCP server."""

    cart = execute_tool("view_cart")

    if not isinstance(cart, dict):
        raise RuntimeError("Invalid cart response")

    if cart.get("success") is False:
        raise RuntimeError(str(cart.get("error")))

    st.session_state.cart = cart

    return cart


def add_tool_trace(name, arguments, result):
    """Store tool activity for display."""

    st.session_state.tool_calls.append(
        {
            "tool": name,
            "arguments": arguments,
            "result": result,
        }
    )


def reset_conversation():
    """Clear chat history without modifying the backend cart."""

    st.session_state.messages = []
    st.session_state.tool_calls = []
    st.session_state.pending_preview = None


initialize_session()


# Sidebar for user preferences and session management
with st.sidebar:

    st.title("🍽️ Twiggy Genie")

    st.caption("AI-Powered Food Ordering Assistant")

    st.divider()

    st.subheader("⚙️ Application")

    st.write("🐍 Backend: FastAPI")
    st.write("🤖 AI: Google Gemini")
    st.write("🔌 Integration: MCP")
    st.write("💬 Frontend: Streamlit")

    st.divider()

    st.subheader("👤 Your Preferences")

    city = st.selectbox(
        "City",
        [
            "Bengaluru",
            "Mumbai",
            "Delhi",
            "Hyderabad",
            "Chennai",
            "Pune",
        ],
        disabled=bool(st.session_state.token),
    )

    diet = st.selectbox(
        "Dietary Preference",
        [
            "veg",
            "jain",
            "eggetarian",
            "nonveg",
        ],
        disabled=bool(st.session_state.token),
    )

    allergen_text = st.text_input(
        "Allergens",
        value="peanut",
        help="Separate multiple allergens with commas.",
        disabled=bool(st.session_state.token),
    )

    budget = st.number_input(
        "Default Budget (₹)",
        min_value=1,
        max_value=100000,
        value=500,
        step=100,
        disabled=bool(st.session_state.token),
    )

    st.divider()

    if not st.session_state.token:

        if st.button(
            "🚀 Start Ordering Session",
            type="primary",
            use_container_width=True,
        ):

            profile = {
                "city": city,
                "diet": diet,
                "allergens": [
                    value.strip()
                    for value in allergen_text.split(",")
                    if value.strip()
                ],
                "budget": int(budget),
            }

            try:

                with st.spinner("Creating your session..."):

                    token = create_test_user(profile)

                st.session_state.token = token
                st.session_state.profile = profile

                reset_conversation()

                st.session_state.cart = None
                st.session_state.last_order = None

                st.rerun()

            except Exception as error:

                st.error(
                    f"Unable to start session: {error}"
                )

    else:

        st.success("✅ Authenticated MCP session active")

        profile = st.session_state.profile or {}

        st.write(
            "**City:**",
            profile.get("city", "Not selected"),
        )

        st.write(
            "**Diet:**",
            profile.get("diet", "Not selected"),
        )

        st.write(
            "**Budget:**",
            f"₹{profile.get('budget', 500)}",
        )

        if st.button(
            "🔄 Start New Session",
            use_container_width=True,
        ):

            st.session_state.token = None
            st.session_state.profile = None
            st.session_state.cart = None
            st.session_state.last_order = None

            reset_conversation()

            st.rerun()

    st.divider()

    if st.button(
        "🗑️ Clear Conversation",
        use_container_width=True,
    ):

        reset_conversation()
        st.rerun()


# Main application interface
st.title("🧞 Twiggy Genie")

st.write(
    "Your AI-powered food ordering assistant."
)

st.caption(
    "Find restaurants, explore menus, "
    "manage your cart, and order using natural language."
)

chat_column, cart_column = st.columns(
    [3, 1],
    gap="large",
)


# Live cart and tool activity display
with cart_column:

    st.subheader("🛒 Live Shopping Cart")

    if not st.session_state.token:

        st.info(
            "Start an ordering session to view your cart."
        )

    else:

        try:

            cart = refresh_cart()

            items = cart.get("items", [])

            if not items:

                st.info("Your cart is currently empty.")

            else:

                for item in items:

                    st.markdown(
                        f"**{item['dish_name']}**"
                    )

                    st.caption(
                        f"Quantity: {item['quantity']}"
                    )

                    st.write(
                        f"₹{item['subtotal']}"
                    )

                    st.divider()

                st.metric(
                    "Cart Total",
                    f"₹{cart['total_amount']}",
                )

                budget_info = cart.get("budget", {})

                if not budget_info.get(
                    "within_budget",
                    True,
                ):

                    st.warning(
                        "Your cart exceeds your default budget."
                    )

                if budget_info.get(
                    "requires_extra_confirmation",
                    False,
                ):

                    st.warning(
                        "Additional approval is required "
                        "for orders above ₹2,000."
                    )

        except Exception as error:

            st.error(
                f"Unable to load cart: {error}"
            )

    st.divider()

    st.subheader("🔧 MCP Tool Activity")

    tool_calls = st.session_state.tool_calls

    if not tool_calls:

        st.caption("No MCP tools called yet.")

    else:

        for index, call in enumerate(
            reversed(tool_calls[-10:]),
            start=1,
        ):

            with st.expander(
                f"{index}. {call['tool']}"
            ):

                st.write("Arguments")

                arguments = dict(
                    call.get("arguments") or {}
                )

                if "confirmation_id" in arguments:
                    arguments["confirmation_id"] = "[redacted]"

                st.json(arguments)

                st.write("Result")

                result = call.get("result")

                if isinstance(result, dict):
                    safe_result = dict(result)

                    if "confirmation_id" in safe_result:
                        safe_result["confirmation_id"] = "[redacted]"

                    st.json(safe_result)
                else:
                    st.write(result)


# Chat interface and conversation management
with chat_column:

    st.subheader("💬 Chat with Genie")

    if not st.session_state.token:

        st.info(
            "👈 Choose your preferences and click "
            "'Start Ordering Session' to begin."
        )

    elif not st.session_state.messages:

        with st.chat_message("assistant"):

            st.write(
                "Hello! 👋 I'm Genie, your Twiggy food assistant."
            )

            st.write(
                "Tell me what you'd like to eat!"
            )

            st.caption(
                "Try asking for vegetarian food, "
                "restaurant menus, or cart updates."
            )

    # Display chat history from session state on app rerun
    for message in st.session_state.messages:

        with st.chat_message(message["role"]):

            st.write(message["content"])

    # Display pending order preview if available
    preview = st.session_state.pending_preview

    if preview:

        st.divider()

        st.subheader("✅ Review Your Order")

        st.warning(
            "Please review the order details carefully "
            "before confirming."
        )

        for item in preview.get("items", []):

            st.write(
                f"**{item['dish_name']}** "
                f"× {item['quantity']}"
            )

            st.caption(
                f"Subtotal: ₹{item['subtotal']}"
            )

        st.metric(
            "Order Total",
            f"₹{preview.get('total_amount', 0)}",
        )

        budget_info = preview.get("budget", {})

        over_budget = not budget_info.get(
            "within_budget",
            True,
        )

        budget_approved = True

        if over_budget:
            st.warning(
                "Your order exceeds your default budget. "
                "Please explicitly approve the higher amount."
            )

            budget_approved = st.checkbox(
                "I approve spending above my default budget",
                key="budget_approval",
            )

        if not budget_info.get("within_budget", True):

            st.warning(
                "This order exceeds your default budget."
            )

        requires_extra = preview.get(
            "requires_extra_confirmation",
            False,
        )

        extra_approved = False

        if requires_extra:

            st.error(
                "This order exceeds ₹2,000. "
                "Additional approval is required."
            )

            extra_approved = st.checkbox(
                "I explicitly approve this order above ₹2,000",
                key="extra_order_approval",
            )

        confirm_column, cancel_column = st.columns(2)

        with confirm_column:

            if st.button(
                "✅ Confirm Order",
                type="primary",
                use_container_width=True,
                disabled=(
                    (over_budget and not budget_approved)
                    or (requires_extra and not extra_approved)
                ),
            ):

                try:

                    with st.spinner("Placing your order..."):

                        result = execute_tool(
                            "place_order",
                            {
                                "confirmation_id": (
                                    preview["confirmation_id"]
                                ),
                                "confirm": True,
                                "extra_confirm": (
                                    requires_extra
                                    and extra_approved
                                ),
                                "budget_confirm": budget_approved,
                            },
                        )

                    add_tool_trace(
                        "place_order",
                        {
                            "confirmation_id": "[redacted]",
                            "confirm": True,
                            "extra_confirm": (
                                requires_extra
                                and extra_approved
                            ),
                        },
                        result,
                    )

                    if (
                        isinstance(result, dict)
                        and result.get("order_id")
                    ):

                        order_id = result["order_id"]

                        st.session_state.last_order = order_id

                        st.session_state.messages.append(
                            {
                                "role": "assistant",
                                "content": (
                                    "✅ Your order was placed successfully! "
                                    f"Order ID: {order_id}"
                                ),
                            }
                        )

                        st.session_state.pending_preview = None

                        st.rerun()

                    else:

                        st.error(
                            f"Order placement failed: {result}"
                        )

                except Exception as error:

                    st.error(
                        f"Order placement failed: {error}"
                    )

        with cancel_column:

            if st.button(
                "❌ Not Now",
                use_container_width=True,
            ):

                st.session_state.pending_preview = None

                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": (
                            "No order was placed. "
                            "You can continue editing your cart."
                        ),
                    }
                )

                st.rerun()

    # Chat input for user queries and interaction with Genie
    question = st.chat_input(
        "Ask Genie to find or order food...",
        disabled=not bool(st.session_state.token),
    )

    if question:

        st.session_state.pending_preview = None

        st.session_state.messages.append({
            "role": "user",
            "content": question,
        })

        with st.chat_message("user"):
            st.write(question)

        with st.chat_message("assistant"):

            try:

                # Get the actual authenticated cart.
                cart = call_tool("view_cart")

                if not isinstance(cart, dict):
                    raise RuntimeError("Invalid cart response")

                if cart.get("success") is False:
                    raise RuntimeError(str(cart.get("error")))

                cart_items = cart.get("items", [])

                # Check for ambiguous requests.
                clarification = needs_clarification(
                    message=question,
                    cart_items=cart_items,
                )

                if clarification:

                    st.write(clarification)

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": clarification,
                    })

                    st.rerun()

                # Request is sufficiently clear.
                with st.spinner("Genie is thinking..."):

                    result = run_async(
                        run_genie(
                            token=st.session_state.token,
                            messages=st.session_state.messages,
                        )
                    )

                answer = result.get(
                    "answer",
                    "I couldn't generate a response.",
                )

                st.write(answer)

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer,
                })

                for tool in result.get("tool_calls", []):
                    record_tool(
                        tool.get("tool", "unknown"),
                        tool.get("arguments", {}),
                        tool.get("result", {}),
                    )

                if result.get("preview"):
                    st.session_state.pending_preview = (
                        result["preview"]
                    )

                st.rerun()

            except Exception as error:

                from agent.error_handler import log_error

                log_error("Genie chat request", error)

                st.error(
                    "Genie couldn't complete your request. "
                    "Please check your cart before retrying."
                )

                if (
                    st.session_state.messages
                    and st.session_state.messages[-1]["role"] == "user"
                ):
                    st.session_state.messages.pop()