
"use client";

import { useState } from "react";
import {
  useAuth,
  SignInButton,
  UserButton,
} from "@clerk/nextjs";

const API_URL = process.env.NEXT_PUBLIC_API_BASE_URL;

type ChatResponse = {
  conversation_id: string;
  message: string;
  tool_results: Array<Record<string, unknown>>;
};

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

export default function AuthCheckPage() {
  const { isLoaded, isSignedIn, getToken } = useAuth();

  const [result, setResult] = useState("");
  const [loading, setLoading] = useState(false);

  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [chatLoading, setChatLoading] = useState(false);
  const [toolResults, setToolResults] = useState<
    Array<Record<string, unknown>>
  >([]);

  async function testBackendAuthentication() {
    setLoading(true);
    setResult("");

    try {
      const token = await getToken();

      if (!token) {
        throw new Error("No active Clerk session token.");
      }

      const response = await fetch(`${API_URL}/api/users/me`, {
        method: "GET",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Authentication failed.");
      }

      setResult(JSON.stringify(data, null, 2));
    } catch (error) {
      setResult(
        error instanceof Error ? error.message : "Something went wrong."
      );
    } finally {
      setLoading(false);
    }
  }

  async function sendMessage() {
    const text = message.trim();

    if (!text || chatLoading) return;

    setChatLoading(true);
    setMessage("");

    setMessages((previous) => [
      ...previous,
      { role: "user", content: text },
    ]);

    try {
      const token = await getToken();

      if (!token) {
        throw new Error("No active Clerk session token.");
      }

      const response = await fetch(`${API_URL}/api/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          message: text,
          conversation_id: conversationId,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Chat request failed.");
      }

      const chatData = data as ChatResponse;

      setConversationId(chatData.conversation_id);

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: chatData.message,
        },
      ]);

      setToolResults(chatData.tool_results || []);
    } catch (error) {
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content:
            error instanceof Error
              ? `Error: ${error.message}`
              : "Something went wrong.",
        },
      ]);
    } finally {
      setChatLoading(false);
    }
  }

  function startNewChat() {
    setMessages([]);
    setConversationId(null);
    setToolResults([]);
    setMessage("");
  }

  if (!isLoaded) {
    return <main>Loading authentication...</main>;
  }

  if (!isSignedIn) {
    return (
      <main style={{ padding: 40 }}>
        <h1>Twiggy Genie Authentication Test</h1>
        <p>Please sign in using Clerk to test the backend.</p>

        <SignInButton mode="modal">
          <button>Sign in</button>
        </SignInButton>
      </main>
    );
  }

  return (
    <main
      style={{
        maxWidth: 850,
        margin: "0 auto",
        padding: 40,
        fontFamily: "Arial, sans-serif",
      }}
    >
      <h1>Twiggy Genie Backend & Chat Test</h1>

      <p>Clerk session: Active</p>
      <UserButton />

      <section style={{ marginTop: 30 }}>
        <h2>Backend Authentication</h2>

        <button
          onClick={testBackendAuthentication}
          disabled={loading}
        >
          {loading ? "Verifying..." : "Test FastAPI Authentication"}
        </button>

        {result && (
          <pre
            style={{
              marginTop: 16,
              padding: 16,
              background: "#f3f4f6",
              borderRadius: 8,
              whiteSpace: "pre-wrap",
              overflowX: "auto",
            }}
          >
            {result}
          </pre>
        )}
      </section>

      <hr style={{ margin: "32px 0" }} />

      <section>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <h2>Twiggy Genie Chatbot</h2>

          <button onClick={startNewChat}>
            New Chat
          </button>
        </div>

        <p style={{ color: "#666", fontSize: 14 }}>
          Send a message to test your AI backend.
        </p>

        {conversationId && (
          <p style={{ fontSize: 12, color: "#888" }}>
            Conversation ID: {conversationId}
          </p>
        )}

        <div
          style={{
            minHeight: 300,
            maxHeight: 500,
            overflowY: "auto",
            border: "1px solid #ddd",
            borderRadius: 10,
            padding: 16,
            marginTop: 16,
            background: "#fafafa",
          }}
        >
          {messages.length === 0 && (
            <p style={{ color: "#888", textAlign: "center" }}>
              Your conversation will appear here.
            </p>
          )}

          {messages.map((item, index) => (
            <div
              key={index}
              style={{
                display: "flex",
                justifyContent:
                  item.role === "user" ? "flex-end" : "flex-start",
                marginBottom: 14,
              }}
            >
              <div
                style={{
                  maxWidth: "80%",
                  padding: "12px 16px",
                  borderRadius: 12,
                  background:
                    item.role === "user" ? "#f97316" : "#e5e7eb",
                  color:
                    item.role === "user" ? "#fff" : "#111",
                  whiteSpace: "pre-wrap",
                  overflowWrap: "anywhere",
                }}
              >
                <strong style={{ display: "block", marginBottom: 5 }}>
                  {item.role === "user" ? "You" : "Twiggy Genie"}
                </strong>
                {item.content}
              </div>
            </div>
          ))}

          {chatLoading && (
            <p style={{ color: "#666" }}>
              Twiggy Genie is thinking...
            </p>
          )}
        </div>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            void sendMessage();
          }}
          style={{
            display: "flex",
            gap: 10,
            marginTop: 16,
          }}
        >
          <input
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            placeholder="Ask Twiggy Genie something..."
            disabled={chatLoading}
            style={{
              flex: 1,
              padding: 13,
              border: "1px solid #ccc",
              borderRadius: 8,
              fontSize: 15,
            }}
          />

          <button
            type="submit"
            disabled={chatLoading || !message.trim()}
            style={{
              padding: "12px 22px",
              border: "none",
              borderRadius: 8,
              background: "#f97316",
              color: "#fff",
              cursor: "pointer",
            }}
          >
            {chatLoading ? "Sending..." : "Send"}
          </button>
        </form>

        {toolResults.length > 0 && (
          <details style={{ marginTop: 20 }}>
            <summary>View backend tool results</summary>
            <pre
              style={{
                padding: 12,
                background: "#f3f4f6",
                borderRadius: 8,
                whiteSpace: "pre-wrap",
                overflowX: "auto",
              }}
            >
              {JSON.stringify(toolResults, null, 2)}
            </pre>
          </details>
        )}
      </section>
    </main>
  );
}
