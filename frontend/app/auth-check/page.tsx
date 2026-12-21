
"use client";

import { useState } from "react";
import {
  useAuth,
  SignInButton,
  UserButton,
} from "@clerk/nextjs";

const API_URL = process.env.NEXT_PUBLIC_API_BASE_URL;

export default function AuthCheckPage() {
  const { isLoaded, isSignedIn, getToken } = useAuth();

  const [result, setResult] = useState("");
  const [loading, setLoading] = useState(false);

  async function testBackendAuthentication() {
    setLoading(true);
    setResult("");

    try {
      // Get the current Clerk session JWT.
      const token = await getToken();

      if (!token) {
        throw new Error("No active Clerk session token.");
      }

      // Send the token to FastAPI for verification.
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
    <main style={{ padding: 40 }}>
      <h1>Twiggy Genie Authentication Test</h1>

      <p>Clerk session: Active</p>
      <UserButton />

      <div style={{ marginTop: 24 }}>
        <button
          onClick={testBackendAuthentication}
          disabled={loading}
        >
          {loading ? "Verifying..." : "Test FastAPI Authentication"}
        </button>
      </div>

      {result && (
        <pre style={{ marginTop: 24, whiteSpace: "pre-wrap" }}>
          {result}
        </pre>
      )}
    </main>
  );
}
