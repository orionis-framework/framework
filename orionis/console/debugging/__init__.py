"""
Expose opt-in debugger support for console commands.

Keep the optional adapter unloaded until a session starts.
"""

from orionis.console.debugging.debugger import Debugger, DebuggerError, debugger_status

__all__ = ["Debugger", "DebuggerError", "debugger_status"]
