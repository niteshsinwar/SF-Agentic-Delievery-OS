import { useState, useEffect, useCallback, useRef } from "react";
import { API_CONFIG } from "../config";

/**
 * Hook for managing a WebSocket connection to the Agent chat service
 * @param {string} projectId - The project ID
 * @param {string} stage - The current stage
 * @param {Object} options - Optional callbacks
 * @param {Function} options.onOutputReady - Called when agent generates a new output file
 * @param {boolean} enabled - Whether to connect (default: true)
 */
export const useAgentChat = (projectId, stage, options = {}, enabled = true) => {
  const { onOutputReady } = options;

  const [messages, setMessages] = useState([]);
  const [isConnected, setIsConnected] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  const [error, setError] = useState(null);

  const ws = useRef(null);
  const messageBufferRef = useRef(""); // Buffer incoming streams
  const onOutputReadyRef = useRef(onOutputReady);

  // Keep callback ref updated
  useEffect(() => {
    onOutputReadyRef.current = onOutputReady;
  }, [onOutputReady]);

  // Clear messages when projectId or stage changes
  useEffect(() => {
    setMessages([]);
    messageBufferRef.current = "";
    setIsTyping(false);
    setError(null);
  }, [projectId, stage]);

  const connect = useCallback(() => {
    // Don't connect if disabled (e.g., read-only mode)
    if (!enabled || !projectId || !stage) return;

    // Prevent reconnect loops if the socket is already starting
    if (
      ws.current &&
      (ws.current.readyState === WebSocket.CONNECTING ||
        ws.current.readyState === WebSocket.OPEN)
    ) {
      return;
    }

    const url = `${API_CONFIG.WS_URL}/${projectId}/chat?stage=${stage}`;

    ws.current = new WebSocket(url);

    ws.current.onopen = () => {
      setIsConnected(true);
      setError(null);
    };

    ws.current.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        const { type, data } = payload;

        switch (type) {
          case "status":
            if (data === "connected") {
              // Start of fresh connection
            }
            break;
          case "history":
            // Data is the JSON string of ChatMessage object
            const parsedHistory = JSON.parse(data);
            // Clean up any system commands that were incorrectly saved in history
            if (parsedHistory.content) {
              parsedHistory.content = parsedHistory.content
                .replace(/\[SYSTEM:FILE_GENERATED:[^\]]+\]/g, "")
                .trim();
            }
            // Skip empty messages after cleanup
            if (!parsedHistory.content) break;
            // Prepend or append history initially
            setMessages((prev) => {
              // Check if already in history to prevent dupes on re-connect
              // Use timestamp for deduplication since content may be identical
              const exists = prev.find(
                (m) => m.timestamp === parsedHistory.timestamp,
              );
              if (exists) return prev;
              return [...prev, parsedHistory];
            });
            break;
          case "text_chunk":
            // Agent is typing a response, append to buffer
            messageBufferRef.current += data || "";
            // Capture the string synchronously right now before message_end clears the buffer!
            const currentText = "" + messageBufferRef.current;

            setIsTyping(true);
            setMessages((prev) => {
              const newMsgs = [...prev];
              const lastIdx = newMsgs.length - 1;
              const lastMsg = newMsgs[lastIdx];

              if (
                lastMsg &&
                lastMsg.role === "assistant" &&
                lastMsg.isStreaming
              ) {
                // Ensure a new object and string primitive to force React re-render
                newMsgs[lastIdx] = {
                  ...lastMsg,
                  content: currentText,
                };
              } else {
                newMsgs.push({
                  role: "assistant",
                  content: currentText,
                  isStreaming: true,
                });
              }
              return newMsgs;
            });
            break;
          case "message_end":
            // Agent finished typing
            setIsTyping(false);
            setMessages((prev) => {
              const newMsgs = [...prev];
              const lastIdx = newMsgs.length - 1;
              const lastMsg = newMsgs[lastIdx];

              if (lastMsg && lastMsg.role === "assistant") {
                // Create a new object to finalize
                newMsgs[lastIdx] = {
                  ...lastMsg,
                  isStreaming: false,
                };
              }
              return newMsgs;
            });
            messageBufferRef.current = ""; // Reset buffer
            break;
          case "output_ready":
            // Special event signaling a new file was created.
            // Add a system message
            setMessages((prev) => [
              ...prev,
              {
                role: "system",
                content: `Agent generated a new output file: ${data}`,
              },
            ]);
            // Call the callback to trigger file list refresh
            if (onOutputReadyRef.current) {
              onOutputReadyRef.current(data);
            }
            break;
          case "error":
            // Backend sent an error (processing failure, already-busy, etc.)
            setIsTyping(false);
            setMessages((prev) => [
              ...prev,
              {
                role: "assistant",
                content: `⚠️ ${data || "An error occurred. Please try again."}`,
                isError: true,
              },
            ]);
            break;
          default:
            console.warn("Unknown message type:", type);
        }
      } catch (err) {
        console.error("Error parsing websocket message", err);
      }
    };

    ws.current.onerror = () => {
      setError("WebSocket connection error.");
      setIsConnected(false);
    };

    ws.current.onclose = () => {
      setIsConnected(false);
    };
  }, [projectId, stage, enabled]);

  useEffect(() => {
    connect();
    return () => {
      if (ws.current) {
        ws.current.close();
        ws.current = null;
      }
    };
  }, [connect]);

  const sendMessage = (text) => {
    if (ws.current && ws.current.readyState === WebSocket.OPEN) {
      ws.current.send(text);
      // Optimistically add user message to UI
      setMessages((prev) => [...prev, { role: "user", content: text }]);
    } else {
      setError("Cannot send, not connected.");
    }
  };

  const clearConversation = async () => {
    try {
      const res = await fetch(
        `${API_CONFIG.BASE_URL}/projects/${projectId}/stages/${stage}/chat`,
        {
          method: "DELETE",
        },
      );
      if (res.ok) {
        setMessages([]);
        messageBufferRef.current = "";
        setError(null);
        // We reconnect to get a fresh start from the agent
        connect();
      } else {
        setError("Failed to clear conversation on server.");
      }
    } catch (err) {
      console.error("Error clearing conversation:", err);
      setError("Error clearing conversation.");
    }
  };

  return {
    messages,
    isConnected,
    isTyping,
    error,
    sendMessage,
    reconnect: connect,
    clearConversation,
  };
};
