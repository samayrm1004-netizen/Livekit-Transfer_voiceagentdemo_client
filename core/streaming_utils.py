"""
Utilities for streaming tokens into sentence-sized chunks for TTS.
"""
import re
import asyncio

# Regex to detect sentence boundaries (rough approximation for TTS streaming)
SENTENCE_END_PATTERN = re.compile(r'([.?!]+\s+|[.?!]+$)')

class SentenceChunker:
    """
    Consumes a stream of tokens, buffers them, and yields 
    full sentences as they form, optimized for TTS batches.
    """
    def __init__(self):
        self.buffer = ""

    def process_token(self, token: str):
        """
        Add a token to the buffer.
        Returns a complete sentence if one was formed, else None.
        """
        self.buffer += token
        
        # Simple heuristic: send when we see punctuation followed by space, or just punctuation if it's the end.
        match = SENTENCE_END_PATTERN.search(self.buffer)
        if match:
            split_idx = match.end()
            sentence = self.buffer[:split_idx].strip()
            self.buffer = self.buffer[split_idx:]
            
            # Avoid sending tiny empty fragments
            if len(sentence) > 1:
                return sentence
        
        return None

    def flush(self):
        """Return anything remaining in the buffer."""
        clean = self.buffer.strip()
        self.buffer = ""
        return clean if len(clean) > 0 else None
