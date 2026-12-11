"""Open Memory Protocol (OMP) experimental code.

Public API:
- MemoryDirectory: a validated OMP memory root
- MemoryFile: a single markdown file within an OMP memory root
- load_memory(path): load and validate an OMP memory directory
- validate_memory(path): validate structure without loading contents
- HarnessContext: the object a conforming harness passes to an agent
"""

from open_memory_protocol.loader import load_memory
from open_memory_protocol.types import HarnessContext, MemoryDirectory, MemoryFile
from open_memory_protocol.validator import ValidationError, validate_memory

__version__ = "0.1.0"
__all__ = [
    "HarnessContext",
    "MemoryDirectory",
    "MemoryFile",
    "ValidationError",
    "load_memory",
    "validate_memory",
]
