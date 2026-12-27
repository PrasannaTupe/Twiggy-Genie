"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  SignInButton,
  SignUpButton,
  UserButton,
  useAuth,
} from "@clerk/nextjs";
import { apiRequest } from "@/lib/api";

type Restaurant = {
  id: string;
  name: string;
  city?: string;
  cuisine?: string;
  description?: string;
  rating?: number;
  price_band?: string;
  is_open?: boolean;
  open_hours?: string | null;
};

type RestaurantFilterOptions = {
  cities: string[];
  cuisines: string[];
  price_bands: number[];
  total_restaurants: number;
};

const RESTAURANTS_PER_PAGE = 12;

type Dish = {
  id: string;
  restaurant_id?: string;
  name: string;
  veg_type?: string;
  jain_friendly?: boolean;
  spice_level?: number;
  price?: number | string;
  rating?: number;
  prep_minutes?: number;
  is_available?: boolean;
  allergens?: string[] | null;
  allergen_data_status?: string | null;
};

type CartItem = {
  id: string;
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: number | string;
  line_total: number | string;
};

type Cart = {
  id: string;
  restaurant_id: string;
  restaurant_name?: string;
  status?: string;
  version?: number;
  items: CartItem[];
  subtotal: number | string;
};

type OrderStatusHistoryEntry = {
  previous_status?: string | null;
  new_status?: string | null;
  status?: string | null;
  notes?: string | null;
  created_at?: string;
};

type Order = {
  id: string;
  status?: string;
  restaurant_id?: string;
  subtotal?: number | string;
  total_amount?: number | string;
  delivery_address?: string;
  estimated_delivery_minutes?: number | null;
  created_at?: string;
  items?: CartItem[];
  status_history?: OrderStatusHistoryEntry[];
};

type Profile = {
  dietary_preferences?: string[];
  allergens?: string[];
  city?: string | null;
  budget_min?: number | null;
  budget_max?: number | null;
  delivery_address?: string | null;
  delivery_lat?: number | null;
  delivery_lng?: number | null;
  additional_preferences?: Record<string, unknown> | null;
};

type Tab = "discover" | "cart" | "orders" | "profile" | "genie";
type ChatMessage = {
  id: string;
  role: "user" | "assistant" | "error";
  content: string;
  createdAt: string;
};

type ChatThread = {
  id: string;
  conversationId: string | null;
  title: string;
  updatedAt: string;
  messages: ChatMessage[];
};

type ChatApiResponse = {
  conversation_id: string;
  message: string;
  tool_results?: unknown[];
};

type ConversationSummary = {
  id: string;
  title: string | null;
  created_at: string;
  updated_at: string;
};

type ConversationListResponse = {
  conversations: ConversationSummary[];
};

type ConversationMessagesResponse = {
  conversation_id: string;
  messages: Array<{
    id: string;
    role: "user" | "assistant";
    content: string;
    created_at: string;
  }>;
};

function renderInlineMarkdown(text: string): React.ReactNode[] {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
  return tokens.map((token, idx) => {
    if (token.startsWith("**") && token.endsWith("**") && token.length > 4) {
      return (
        <strong key={idx} style={{ color: "#2b1c11", fontWeight: 700 }}>
          {token.slice(2, -2)}
        </strong>
      );
    }
    if (token.startsWith("`") && token.endsWith("`") && token.length > 2) {
      return (
        <code
          key={idx}
          style={{
            backgroundColor: "#fff1e4",
            color: "#9a3412",
            padding: "0.1rem 0.35rem",
            borderRadius: "6px",
            fontSize: "0.86em",
            fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
          }}
        >
          {token.slice(1, -1)}
        </code>
      );
    }
    if (token.startsWith("*") && token.endsWith("*") && token.length > 2) {
      return <em key={idx}>{token.slice(1, -1)}</em>;
    }
    return <span key={idx}>{token}</span>;
  });
}

function FormattedMessage({ content }: { content: string }) {
  const blocks = content.replace(/\r\n/g, "\n").split(/```([\s\S]*?)```/g);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.55rem" }}>
      {blocks.map((block, blockIdx) => {
        // Odd indexes are fenced code blocks
        if (blockIdx % 2 === 1) {
          const cleaned = block.replace(/^[a-zA-Z0-9_-]*\n/, "");
          return (
            <pre
              key={blockIdx}
              style={{
                margin: 0,
                padding: "0.75rem 0.9rem",
                borderRadius: "10px",
                backgroundColor: "#2b1c11",
                color: "#fff7ed",
                fontSize: "0.84rem",
                overflowX: "auto",
                lineHeight: 1.5,
              }}
            >
              <code>{cleaned}</code>
            </pre>
          );
        }

        const lines = block.split("\n");
        const elements: React.ReactNode[] = [];
        let listItems: string[] = [];
        let listType: "ul" | "ol" | null = null;

        const flushList = (keyPrefix: string) => {
          if (!listItems.length || !listType) return;
          const Tag = listType;
          elements.push(
            <Tag
              key={`${keyPrefix}-list`}
              style={{
                margin: "0.15rem 0",
                paddingLeft: "1.25rem",
                display: "flex",
                flexDirection: "column",
                gap: "0.28rem",
              }}
            >
              {listItems.map((item, i) => (
                <li key={i} style={{ lineHeight: 1.5 }}>
                  {renderInlineMarkdown(item)}
                </li>
              ))}
            </Tag>,
          );
          listItems = [];
          listType = null;
        };

        lines.forEach((rawLine, lineIdx) => {
          const line = rawLine.trim();
          if (!line) {
            flushList(`${blockIdx}-${lineIdx}`);
            return;
          }

          if (/^#{1,3}\s+/.test(line)) {
            flushList(`${blockIdx}-${lineIdx}`);
            const text = line.replace(/^#{1,3}\s+/, "");
            elements.push(
              <div
                key={`${blockIdx}-${lineIdx}-h`}
                style={{
                  fontWeight: 700,
                  fontSize: "1rem",
                  color: "#2b1c11",
                  marginTop: "0.25rem",
                }}
              >
                {renderInlineMarkdown(text)}
              </div>,
            );
            return;
          }

          if (/^[-*•]\s+/.test(line)) {
            if (listType === "ol") flushList(`${blockIdx}-${lineIdx}`);
            listType = "ul";
            listItems.push(line.replace(/^[-*•]\s+/, ""));
            return;
          }

          if (/^\d+\.\s+/.test(line)) {
            if (listType === "ul") flushList(`${blockIdx}-${lineIdx}`);
            listType = "ol";
            listItems.push(line.replace(/^\d+\.\s+/, ""));
            return;
          }

          flushList(`${blockIdx}-${lineIdx}`);
          elements.push(
            <p
              key={`${blockIdx}-${lineIdx}-p`}
              style={{ margin: 0, lineHeight: 1.55 }}
            >
              {renderInlineMarkdown(line)}
            </p>,
          );
        });

        flushList(`${blockIdx}-end`);
        return <div key={blockIdx} style={{ display: "flex", flexDirection: "column", gap: "0.35rem" }}>{elements}</div>;
      })}
    </div>
  );
}

function asArray<T>(value: unknown): T[] {
  if (Array.isArray(value)) return value as T[];

  if (value && typeof value === "object") {
    const record = value as Record<string, unknown>;

    for (const key of [
      "items",
      "results",
      "data",
      "restaurants",
      "dishes",
      "orders",
    ]) {
      if (Array.isArray(record[key])) return record[key] as T[];
    }
  }

  return [];
}

function money(value: number | string | null | undefined) {
  const amount = Number(value ?? 0);

  if (!Number.isFinite(amount)) return "₹0";

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(amount);
}

const ORDER_STATUS_LABELS: Record<string, string> = {
  placed: "Order placed",
  confirmed: "Order confirmed",
  preparing: "Preparing your food",
  ready: "Food ready",
  out_for_delivery: "Out for delivery",
  delivered: "Delivered",
  cancelled: "Cancelled",
};

const ORDER_PROGRESSION_STEPS = [
  "placed",
  "confirmed",
  "preparing",
  "ready",
  "out_for_delivery",
  "delivered",
] as const;

function normalizeOrderStatus(value?: string | null): string {
  return (value || "").trim().toLowerCase();
}

function prettyStatus(value?: string | null) {
  const key = normalizeOrderStatus(value);
  if (!key) return "Status update";
  return ORDER_STATUS_LABELS[key] ?? "Status update";
}

function formatOrderTimestamp(value?: string | null): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";

  const datePart = new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(date);

  const timePart = new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).format(date);

  return `${datePart}, ${timePart}`;
}

function formatTime24To12(timeStr: string): string | null {
  const match = /^(\d{1,2}):(\d{2})$/.exec(timeStr.trim());
  if (!match) return null;
  const hours = Number(match[1]);
  const minutes = match[2];
  if (!Number.isFinite(hours) || hours < 0 || hours > 23) return null;
  const suffix = hours >= 12 ? "PM" : "AM";
  const h12 = hours % 12 === 0 ? 12 : hours % 12;
  return `${h12}:${minutes} ${suffix}`;
}

function formatOpenHours(openHours?: string | null): string | null {
  if (!openHours || !openHours.trim()) return null;
  const parts = openHours.split(/[-–]/);
  if (parts.length !== 2) return openHours.trim();
  const start = formatTime24To12(parts[0]);
  const end = formatTime24To12(parts[1]);
  if (start && end) return `${start} – ${end}`;
  return openHours.trim();
}

function isRestaurantOpenNow(restaurant: Restaurant): boolean {
  if (restaurant.open_hours && restaurant.open_hours.trim()) {
    const parts = restaurant.open_hours.split(/[-–]/);
    if (parts.length === 2) {
      const startMatch = /^(\d{1,2}):(\d{2})$/.exec(parts[0].trim());
      const endMatch = /^(\d{1,2}):(\d{2})$/.exec(parts[1].trim());

      if (startMatch && endMatch) {
        const startMins = Number(startMatch[1]) * 60 + Number(startMatch[2]);
        const endMins = Number(endMatch[1]) * 60 + Number(endMatch[2]);

        const istParts = new Intl.DateTimeFormat("en-GB", {
          timeZone: "Asia/Kolkata",
          hour: "2-digit",
          minute: "2-digit",
          hour12: false,
        }).formatToParts(new Date());

        const hour = Number(istParts.find((p) => p.type === "hour")?.value ?? 0) % 24;
        const minute = Number(istParts.find((p) => p.type === "minute")?.value ?? 0);
        const nowMins = hour * 60 + minute;

        // Overnight range (e.g., 18:00 - 02:00)
        if (endMins < startMins) {
          return nowMins >= startMins || nowMins < endMins;
        }
        // Standard same-day range (e.g., 09:00 - 22:00)
        return nowMins >= startMins && nowMins < endMins;
      }
    }
  }

  return restaurant.is_open !== false;
}

const DISH_ALLERGEN_LABELS: Record<string, string> = {
  dairy: "Dairy",
  egg: "Egg",
  gluten: "Gluten",
  peanut: "Peanuts",
  shellfish: "Shellfish",
  soy: "Soy",
  tree_nut: "Tree nuts",
};

function formatDishAllergenInfo(dish: Dish): string {
  const list = Array.isArray(dish.allergens)
    ? dish.allergens.filter((item): item is string => typeof item === "string" && item.trim() !== "")
    : [];

  if (list.length > 0) {
    const names = list.map((key) => {
      const normalized = key.trim().toLowerCase();
      return DISH_ALLERGEN_LABELS[normalized] ?? key.replaceAll("_", " ");
    });
    return `Contains: ${names.join(", ")}`;
  }

  return "Allergen information unavailable";
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

function splitValues(value: string) {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

type OptionItem = {
  value: string;
  label: string;
};

const DIETARY_OPTIONS: OptionItem[] = [
  { value: "vegetarian", label: "Vegetarian" },
  { value: "eggetarian", label: "Eggetarian" },
  { value: "non-vegetarian", label: "Non-vegetarian" },
  { value: "jain", label: "Jain" },
];

const ALLERGEN_OPTIONS: OptionItem[] = [
  { value: "dairy", label: "Dairy" },
  { value: "egg", label: "Egg" },
  { value: "gluten", label: "Gluten" },
  { value: "peanut", label: "Peanut" },
  { value: "shellfish", label: "Shellfish" },
  { value: "soy", label: "Soy" },
  { value: "tree_nut", label: "Tree nuts" },
];

const ADDITIONAL_PREF_OPTIONS: OptionItem[] = [
  { value: "less spicy", label: "Less spicy" },
  { value: "medium spicy", label: "Medium spicy" },
  { value: "extra spicy", label: "Extra spicy" },
  { value: "no onion", label: "No onion" },
  { value: "no garlic", label: "No garlic" },
  { value: "less oil", label: "Less oil" },
  { value: "no msg", label: "No MSG" },
];

const SPICE_FILTER_OPTIONS: OptionItem[] = [
  { value: "0", label: "No spice (0)" },
  { value: "1", label: "Very mild (1)" },
  { value: "2", label: "Mild (2)" },
  { value: "3", label: "Medium (3)" },
  { value: "4", label: "Spicy (4)" },
  { value: "5", label: "Very spicy (5)" },
];

const DISH_RATING_OPTIONS: OptionItem[] = [
  { value: "4.5", label: "4.5+ ★" },
  { value: "4.0", label: "4.0+ ★" },
  { value: "3.5", label: "3.5+ ★" },
  { value: "3.0", label: "3.0+ ★" },
];

function FilterDropdown({
  label,
  valueLabel,
  active,
  children,
}: {
  label: string;
  valueLabel?: string;
  active?: boolean;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);

  return (
    <div style={{ position: "relative", display: "inline-block" }}>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: "0.4rem",
          padding: "0.45rem 0.9rem",
          borderRadius: "999px",
          border: active ? "1px solid #f97316" : "1px solid #e6d8c8",
          backgroundColor: active ? "#fff1e4" : "#ffffff",
          color: active ? "#c2410c" : "#2b1c11",
          fontSize: "0.88rem",
          fontWeight: active ? 600 : 500,
          cursor: "pointer",
          whiteSpace: "nowrap",
        }}
      >
        <span>{valueLabel ? `${label}: ${valueLabel}` : label}</span>
        <span style={{ fontSize: "0.7rem", opacity: 0.7 }} aria-hidden="true">
          {open ? "▴" : "▾"}
        </span>
      </button>

      {open && (
        <>
          <div
            onClick={() => setOpen(false)}
            style={{ position: "fixed", inset: 0, zIndex: 40 }}
          />
          <div
            style={{
              position: "absolute",
              top: "calc(100% + 0.4rem)",
              left: 0,
              zIndex: 50,
              minWidth: "190px",
              maxHeight: "260px",
              overflowY: "auto",
              padding: "0.65rem 0.85rem",
              borderRadius: "14px",
              border: "1px solid #e6d8c8",
              backgroundColor: "#ffffff",
              boxShadow: "0 12px 30px rgba(24, 16, 10, 0.14)",
              display: "flex",
              flexDirection: "column",
              gap: "0.45rem",
            }}
          >
            {children}
          </div>
        </>
      )}
    </div>
  );
}

function MultiSelectDropdown({
  id,
  options,
  selected,
  placeholder,
  onChange,
}: {
  id: string;
  options: OptionItem[];
  selected: string[];
  placeholder: string;
  onChange: (next: string[]) => void;
}) {
  const toggle = (value: string) => {
    onChange(
      selected.includes(value)
        ? selected.filter((item) => item !== value)
        : [...selected, value],
    );
  };

  const labelFor = (value: string) =>
    options.find((opt) => opt.value === value)?.label ?? value;

  return (
    <div id={id} style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
      {selected.length > 0 && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem" }}>
          {selected.map((value) => (
            <span
              key={value}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "0.35rem",
                padding: "0.3rem 0.65rem",
                borderRadius: "999px",
                backgroundColor: "#fff1e4",
                border: "1px solid #f2c9a0",
                color: "#7c3f00",
                fontSize: "0.85rem",
                fontWeight: 500,
              }}
            >
              {labelFor(value)}
              <button
                type="button"
                onClick={() => toggle(value)}
                aria-label={`Remove ${labelFor(value)}`}
                style={{
                  border: "none",
                  background: "transparent",
                  color: "#7c3f00",
                  cursor: "pointer",
                  padding: 0,
                  lineHeight: 1,
                  fontSize: "0.95rem",
                }}
              >
                ×
              </button>
            </span>
          ))}
        </div>
      )}

      <details
        style={{
          border: "1px solid #e6d8c8",
          borderRadius: "12px",
          backgroundColor: "#ffffff",
          padding: "0.6rem 0.85rem",
        }}
      >
        <summary
          style={{
            cursor: "pointer",
            fontSize: "0.95rem",
            color: selected.length ? "#2b1c11" : "#8a7563",
            userSelect: "none",
            listStyle: "none",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <span>
            {selected.length
              ? `${selected.length} selected`
              : placeholder}
          </span>
          <span aria-hidden="true">▾</span>
        </summary>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))",
            gap: "0.45rem",
            marginTop: "0.75rem",
            paddingTop: "0.65rem",
            borderTop: "1px solid #f2e8dc",
          }}
        >
          {options.map((option) => {
            const isChecked = selected.includes(option.value);
            return (
              <label
                key={option.value}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "0.5rem",
                  fontSize: "0.9rem",
                  color: "#2b1c11",
                  cursor: "pointer",
                }}
              >
                <input
                  type="checkbox"
                  checked={isChecked}
                  onChange={() => toggle(option.value)}
                />
                {option.label}
              </label>
            );
          })}
        </div>
      </details>
    </div>
  );
}

function RestaurantVisual({ index }: { index: number }) {
  const visuals = [
    { emoji: "🍛", className: "food-visual-orange" },
    { emoji: "🥘", className: "food-visual-yellow" },
    { emoji: "🍜", className: "food-visual-pink" },
    { emoji: "🥗", className: "food-visual-green" },
    { emoji: "🍕", className: "food-visual-purple" },
    { emoji: "🍱", className: "food-visual-blue" },
  ];

  const visual = visuals[index % visuals.length];

  return (
    <div className={`restaurant-visual ${visual.className}`}>
      <span>{visual.emoji}</span>
      <span className="visual-sparkle">✦</span>
    </div>
  );
}

export default function AppShell() {
  const { isLoaded, isSignedIn, getToken } = useAuth();

  const [activeTab, setActiveTab] = useState<Tab>("discover");
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [selectedRestaurant, setSelectedRestaurant] =
    useState<Restaurant | null>(null);

  const [cart, setCart] = useState<Cart | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const [selectedOrder, setSelectedOrder] = useState<Order | null>(null);
  const [profile, setProfile] = useState<Profile>({});

  const [search, setSearch] = useState("");
  const [cityFilter, setCityFilter] = useState("");
  const [cuisineFilter, setCuisineFilter] = useState("");
  const [priceBandFilter, setPriceBandFilter] = useState<string>("");
  const [openOnlyFilter, setOpenOnlyFilter] = useState(false);
  const [minRatingFilter, setMinRatingFilter] = useState<string>("");

  const [filterOptions, setFilterOptions] = useState<RestaurantFilterOptions>({
    cities: [],
    cuisines: [],
    price_bands: [],
    total_restaurants: 0,
  });
  const [totalMatchingRestaurants, setTotalMatchingRestaurants] = useState(0);
  const [currentPage, setCurrentPage] = useState(1);
  const [restaurantsLoading, setRestaurantsLoading] = useState(false);
  const [vegFilter, setVegFilter] = useState("all");
  const [jainOnlyFilter, setJainOnlyFilter] = useState(false);
  const [dishSpiceFilter, setDishSpiceFilter] = useState("all");
  const [dishRatingFilter, setDishRatingFilter] = useState("all");
  const [excludedDishAllergens, setExcludedDishAllergens] = useState<string[]>([]);

  const [loading, setLoading] = useState(false);
  const [pageError, setPageError] = useState("");
  const [notice, setNotice] = useState("");

  const [dietarySelected, setDietarySelected] = useState<string[]>([]);
  const [allergenSelected, setAllergenSelected] = useState<string[]>([]);
  const [additionalSelected, setAdditionalSelected] = useState<string[]>([]);
  const [profileCity, setProfileCity] = useState("");
  const [profileAddress, setProfileAddress] = useState("");
  const [budgetMin, setBudgetMin] = useState("");
  const [budgetMax, setBudgetMax] = useState("");

  const [checkoutAddress, setCheckoutAddress] = useState("");
  const [orderBusy, setOrderBusy] = useState(false);

  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [chatBusy, setChatBusy] = useState(false);
  const [chatSidebarOpen, setChatSidebarOpen] = useState(true);
  const [chatThreads, setChatThreads] = useState<ChatThread[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [isListening, setIsListening] = useState(false);
  const recognitionRef = useRef<any>(null);
  const speechBaseInputRef = useRef("");

  const token = useCallback(async () => {
    if (!isSignedIn) return null;
    return getToken();
  }, [getToken, isSignedIn]);

  const loadFilterOptions = useCallback(async () => {
    const data = await apiRequest<RestaurantFilterOptions>(
      "/api/restaurants/filters",
    );
    setFilterOptions({
      cities: Array.isArray(data?.cities) ? data.cities : [],
      cuisines: Array.isArray(data?.cuisines) ? data.cuisines : [],
      price_bands: Array.isArray(data?.price_bands) ? data.price_bands : [],
      total_restaurants: Number(data?.total_restaurants ?? 0),
    });
  }, []);

  const buildRestaurantFilterParams = useCallback(() => {
    const params = new URLSearchParams();
    if (cityFilter) params.set("city", cityFilter);
    if (cuisineFilter) params.set("cuisine", cuisineFilter);
    if (priceBandFilter) params.set("price_band", priceBandFilter);
    if (openOnlyFilter) params.set("is_open", "true");
    if (minRatingFilter) params.set("min_rating", minRatingFilter);
    return params;
  }, [cityFilter, cuisineFilter, priceBandFilter, openOnlyFilter, minRatingFilter]);

  const loadRestaurants = useCallback(
    async (page = currentPage) => {
      setRestaurantsLoading(true);
      try {
        const listParams = buildRestaurantFilterParams();
        listParams.set("limit", String(RESTAURANTS_PER_PAGE));
        listParams.set("offset", String((page - 1) * RESTAURANTS_PER_PAGE));

        const countParams = buildRestaurantFilterParams();
        const countQuery = countParams.toString();

        const [listData, countData] = await Promise.all([
          apiRequest<unknown>(`/api/restaurants?${listParams.toString()}`),
          apiRequest<{ total: number }>(
            `/api/restaurants/count${countQuery ? `?${countQuery}` : ""}`,
          ),
        ]);

        setRestaurants(asArray<Restaurant>(listData));
        setTotalMatchingRestaurants(Number(countData?.total ?? 0));
      } finally {
        setRestaurantsLoading(false);
      }
    },
    [buildRestaurantFilterParams, currentPage],
  );

  const loadCart = useCallback(async () => {
    const authToken = await token();
    if (!authToken) return;

    const data = await apiRequest<Cart | null>("/api/cart", {
      token: authToken,
    });

    setCart(data);
  }, [token]);

  const loadOrders = useCallback(async () => {
    const authToken = await token();
    if (!authToken) return;

    const data = await apiRequest<unknown>("/api/orders", {
      token: authToken,
    });

    setOrders(asArray<Order>(data));
  }, [token]);

  const loadProfile = useCallback(async () => {
    const authToken = await token();
    if (!authToken) return;

    const data = await apiRequest<Profile | { profile?: Profile }>(
      "/api/users/me/profile",
      { token: authToken },
    );

    const result =
      data && "profile" in data && data.profile ? data.profile : data;

    const safeProfile = (result || {}) as Profile;

    setProfile(safeProfile);
    setDietarySelected(
      Array.isArray(safeProfile.dietary_preferences)
        ? safeProfile.dietary_preferences
        : [],
    );
    setAllergenSelected(
      Array.isArray(safeProfile.allergens) ? safeProfile.allergens : [],
    );

    const extraNotes = safeProfile.additional_preferences?.notes;
    setAdditionalSelected(
      Array.isArray(extraNotes)
        ? extraNotes.filter((item): item is string => typeof item === "string")
        : typeof extraNotes === "string" && extraNotes.trim()
          ? splitValues(extraNotes)
          : [],
    );
    setProfileCity(safeProfile.city || "");
    setProfileAddress(safeProfile.delivery_address || "");
    setCheckoutAddress((prev) => prev || safeProfile.delivery_address || "");
    setBudgetMin(
      safeProfile.budget_min === null || safeProfile.budget_min === undefined
        ? ""
        : String(safeProfile.budget_min),
    );
    setBudgetMax(
      safeProfile.budget_max === null || safeProfile.budget_max === undefined
        ? ""
        : String(safeProfile.budget_max),
    );
  }, [token]);

  const loadConversations = useCallback(async () => {
    const authToken = await token();
    if (!authToken) return;

    const data = await apiRequest<ConversationListResponse>(
      "/api/chat/conversations",
      { token: authToken },
    );

    const rows = Array.isArray(data?.conversations) ? data.conversations : [];
    setChatThreads((prev) =>
      rows.map((row) => {
        const existing = prev.find((t) => t.conversationId === row.id);
        return {
          id: existing?.id ?? row.id,
          conversationId: row.id,
          title: row.title || existing?.title || "New chat",
          updatedAt: row.updated_at,
          messages: existing?.messages ?? [],
        };
      }),
    );
  }, [token]);

  const refreshUserData = useCallback(async () => {
    if (!isSignedIn) {
      setCart(null);
      setOrders([]);
      setChatThreads([]);
      return;
    }

    await Promise.all([
      loadCart(),
      loadOrders(),
      loadProfile(),
      loadConversations(),
    ]);
  }, [isSignedIn, loadCart, loadOrders, loadProfile, loadConversations]);

  useEffect(() => {
    loadFilterOptions().catch((error) => setPageError(errorMessage(error)));
  }, [loadFilterOptions]);

  useEffect(() => {
    loadRestaurants(currentPage).catch((error) =>
      setPageError(errorMessage(error)),
    );
  }, [loadRestaurants, currentPage]);

  useEffect(() => {
    if (!isLoaded || !isSignedIn) return;

    refreshUserData().catch((error) => setPageError(errorMessage(error)));
  }, [isLoaded, isSignedIn, refreshUserData]);

  useEffect(() => {
    if (!isLoaded || !isSignedIn || activeTab !== "orders" || !selectedOrder?.id) {
      return;
    }

    const currentStatus = normalizeOrderStatus(selectedOrder.status);
    if (currentStatus === "delivered" || currentStatus === "cancelled") {
      return;
    }

    const orderId = selectedOrder.id;
    let cancelled = false;

    const intervalId = window.setInterval(async () => {
      try {
        const authToken = await token();
        if (!authToken || cancelled) return;

        const latest = await apiRequest<Order>(
          `/api/orders/${encodeURIComponent(orderId)}`,
          { token: authToken },
        );

        if (!cancelled) {
          setSelectedOrder(latest);
        }
      } catch {
        // Keep existing order view if a background poll fails
      }
    }, 10000);

    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [isLoaded, isSignedIn, activeTab, selectedOrder?.id, selectedOrder?.status, token]);

  const filteredRestaurants = useMemo(() => {
    const query = search.toLowerCase().trim();
    if (!query) return restaurants;

    return restaurants.filter(
      (restaurant) =>
        restaurant.name?.toLowerCase().includes(query) ||
        restaurant.cuisine?.toLowerCase().includes(query) ||
        restaurant.city?.toLowerCase().includes(query),
    );
  }, [restaurants, search]);

  const totalPages = Math.max(
    1,
    Math.ceil(totalMatchingRestaurants / RESTAURANTS_PER_PAGE),
  );

  const clearAllFilters = () => {
    setSearch("");
    setCityFilter("");
    setCuisineFilter("");
    setPriceBandFilter("");
    setOpenOnlyFilter(false);
    setMinRatingFilter("");
    setCurrentPage(1);
    setRestaurants([]);
  };

  const changePage = (nextPage: number) => {
    const clamped = Math.max(1, Math.min(totalPages, nextPage));
    if (clamped === currentPage) return;
    setCurrentPage(clamped);
    document
      .getElementById("restaurant-search")
      ?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const filteredDishes = useMemo(() => {
    return dishes.filter((dish) => {
      if (vegFilter !== "all" && dish.veg_type?.toLowerCase() !== vegFilter) {
        return false;
      }
      if (jainOnlyFilter && !dish.jain_friendly) {
        return false;
      }
      if (
        dishSpiceFilter !== "all" &&
        Number(dish.spice_level) !== Number(dishSpiceFilter)
      ) {
        return false;
      }
      if (
        dishRatingFilter !== "all" &&
        Number(dish.rating ?? 0) < Number(dishRatingFilter)
      ) {
        return false;
      }
      if (excludedDishAllergens.length > 0 && Array.isArray(dish.allergens)) {
        const lowerDishAllergens = dish.allergens.map((a) => a.toLowerCase());
        const hasExcluded = excludedDishAllergens.some((ex) =>
          lowerDishAllergens.includes(ex.toLowerCase()),
        );
        if (hasExcluded) return false;
      }
      return true;
    });
  }, [
    dishes,
    vegFilter,
    jainOnlyFilter,
    dishSpiceFilter,
    dishRatingFilter,
    excludedDishAllergens,
  ]);

  const cartCount =
    cart?.items?.reduce((total, item) => total + Number(item.quantity || 0), 0) ||
    0;

  async function openRestaurant(restaurant: Restaurant) {
    setSelectedRestaurant(restaurant);
    setDishes([]);
    setVegFilter("all");
    setJainOnlyFilter(false);
    setDishSpiceFilter("all");
    setDishRatingFilter("all");
    setExcludedDishAllergens([]);
    setPageError("");
    setLoading(true);

    try {
      const data = await apiRequest<unknown>(
        `/api/restaurants/${encodeURIComponent(restaurant.id)}/menu`,
      );

      setDishes(asArray<Dish>(data));
    } catch (error) {
      setPageError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }

  async function addToCart(dish: Dish) {
    if (!isSignedIn) {
      setPageError("Please sign in before adding items to your cart.");
      return;
    }

    setLoading(true);
    setPageError("");
    setNotice("");

    try {
      const authToken = await token();

      const result = await apiRequest<Cart>("/api/cart/items", {
        method: "POST",
        token: authToken,
        body: { dish_id: dish.id, quantity: 1 },
      });

      setCart(result);
      setNotice(`${dish.name} added to your cart.`);
    } catch (error) {
      setPageError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }

  async function updateCartItem(item: CartItem, quantity: number) {
    if (!isSignedIn || !item.id) return;

    setLoading(true);
    setPageError("");

    try {
      const authToken = await token();

      if (quantity <= 0) {
        const result = await apiRequest<Cart>(
          `/api/cart/items/${encodeURIComponent(item.id)}`,
          { method: "DELETE", token: authToken },
        );
        setCart(result);
      } else {
        const result = await apiRequest<Cart>(
          `/api/cart/items/${encodeURIComponent(item.id)}`,
          {
            method: "PATCH",
            token: authToken,
            body: { quantity },
          },
        );
        setCart(result);
      }
    } catch (error) {
      setPageError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }

  async function clearCart() {
    if (!isSignedIn) return;

    setLoading(true);
    setPageError("");

    try {
      const authToken = await token();

      const result = await apiRequest<Cart>("/api/cart", {
        method: "DELETE",
        token: authToken,
      });

      setCart(result);
      setNotice("Your cart has been cleared.");
    } catch (error) {
      setPageError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }

  async function checkout() {
    if (!isSignedIn) {
      setPageError("Please sign in before checking out.");
      return;
    }

    const addressToUse = (
      checkoutAddress.trim() ||
      profile.delivery_address?.trim() ||
      ""
    );

    if (!addressToUse) {
      setPageError("Please enter your delivery address.");
      return;
    }

    setOrderBusy(true);
    setPageError("");
    setNotice("");

    try {
      const authToken = await token();

      const result = await apiRequest<{ order_id: string; message?: string }>(
        "/api/orders/checkout",
        {
          method: "POST",
          token: authToken,
          body: {
            delivery_address: addressToUse,
            idempotency_key: crypto.randomUUID(),
          },
        },
      );

      setNotice(result.message || "Your order has been placed!");
      setCheckoutAddress(profile.delivery_address || "");
      await Promise.all([loadCart(), loadOrders()]);
      setActiveTab("orders");
    } catch (error) {
      setPageError(errorMessage(error));
    } finally {
      setOrderBusy(false);
    }
  }

  async function openOrder(order: Order) {
    setPageError("");

    try {
      const authToken = await token();

      const result = await apiRequest<Order>(
        `/api/orders/${encodeURIComponent(order.id)}`,
        { token: authToken },
      );

      setSelectedOrder(result);
    } catch (error) {
      setPageError(errorMessage(error));
    }
  }

  async function cancelOrder(order: Order) {
    if (!isSignedIn) return;

    const confirmed = window.confirm(
      "Are you sure you want to cancel this order?",
    );

    if (!confirmed) return;

    setLoading(true);
    setPageError("");

    try {
      const authToken = await token();

      await apiRequest(`/api/orders/${encodeURIComponent(order.id)}/cancel`, {
        method: "POST",
        token: authToken,
      });

      setNotice("Cancellation request completed.");
      setSelectedOrder(null);
      await loadOrders();
    } catch (error) {
      setPageError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }

  async function saveProfile() {
    if (!isSignedIn) return;

    const trimmedMin = budgetMin.trim();
    const trimmedMax = budgetMax.trim();
    const parsedMin = trimmedMin === "" ? null : Number(trimmedMin);
    const parsedMax = trimmedMax === "" ? null : Number(trimmedMax);

    if (
      (parsedMin !== null && (!Number.isFinite(parsedMin) || parsedMin < 0)) ||
      (parsedMax !== null && (!Number.isFinite(parsedMax) || parsedMax < 0))
    ) {
      setPageError("Budget values must be valid numbers greater than or equal to 0.");
      return;
    }

    if (parsedMin !== null && parsedMax !== null && parsedMin > parsedMax) {
      setPageError("Minimum budget cannot be greater than maximum budget.");
      return;
    }

    setLoading(true);
    setPageError("");
    setNotice("");

    try {
      const authToken = await token();

      const existingAdditional =
        profile.additional_preferences &&
        typeof profile.additional_preferences === "object" &&
        !Array.isArray(profile.additional_preferences)
          ? profile.additional_preferences
          : {};

      const nextAdditional: Record<string, unknown> = {
        ...existingAdditional,
      };
      if (additionalSelected.length > 0) {
        nextAdditional.notes = additionalSelected;
      } else {
        delete nextAdditional.notes;
      }

      const payload: Profile = {
        dietary_preferences: dietarySelected,
        allergens: allergenSelected,
        city: profileCity.trim() || null,
        delivery_address: profileAddress.trim() || null,
        budget_min: parsedMin,
        budget_max: parsedMax,
        delivery_lat: profile.delivery_lat ?? null,
        delivery_lng: profile.delivery_lng ?? null,
        additional_preferences: nextAdditional,
      };

      const updated = await apiRequest<Profile>("/api/users/me/profile", {
        method: "PATCH",
        token: authToken,
        body: payload,
      });

      setProfile(updated);
      if (updated.delivery_address && !checkoutAddress.trim()) {
        setCheckoutAddress(updated.delivery_address);
      }
      setNotice("Your profile has been saved.");
    } catch (error) {
      setPageError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }

  function upsertThread(
    threadId: string,
    convId: string | null,
    messages: ChatMessage[],
    fallbackTitle?: string,
  ) {
    const firstUserText =
      messages.find((m) => m.role === "user")?.content || fallbackTitle || "New chat";
    const title =
      firstUserText.length > 38 ? `${firstUserText.slice(0, 38)}…` : firstUserText;
    const now = new Date().toISOString();

    setChatThreads((prev) => {
      const exists = prev.some((t) => t.id === threadId);
      const nextThread: ChatThread = {
        id: threadId,
        conversationId: convId,
        title: exists
          ? prev.find((t) => t.id === threadId)?.title || title
          : title,
        updatedAt: now,
        messages,
      };
      const others = prev.filter((t) => t.id !== threadId);
      return [nextThread, ...others];
    });
  }

  function stopMic() {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // Ignore if already stopped
      }
      recognitionRef.current = null;
    }
    setIsListening(false);
  }

  function toggleMic() {
    if (isListening) {
      stopMic();
      return;
    }

    if (typeof window === "undefined") return;

    const SpeechRecognitionCtor =
      (window as any).SpeechRecognition ||
      (window as any).webkitSpeechRecognition;

    if (!SpeechRecognitionCtor) {
      setPageError(
        "Voice typing is not supported in this browser. Please use Google Chrome or Microsoft Edge.",
      );
      return;
    }

    const recognition = new SpeechRecognitionCtor();
    recognition.lang = "en-IN"; // Outputs English + Hinglish in Roman script
    recognition.continuous = true;
    recognition.interimResults = true;

    // Remember whatever text is already in the input box so we append to it
    speechBaseInputRef.current = chatInput ? `${chatInput.trim()} ` : "";
    recognition.onstart = () => {
      setIsListening(true);
    };


    recognition.onresult = (event: any) => {
      let finalText = "";
      let interimText = "";

      for (let i = 0; i < event.results.length; i += 1) {
        const result = event.results[i];
        const text = result[0]?.transcript || "";
        if (result.isFinal) {
          finalText += `${text} `;
        } else {
          interimText += text;
        }
      }

      const combined = `${speechBaseInputRef.current}${finalText}${interimText}`;
      setChatInput(combined.replace(/\s+/g, " ").trimStart());
    };

    recognition.onerror = (event: any) => {
      console.error("[MIC] error:", event.error, event);
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        setPageError(
          "Microphone permission was denied. Please allow mic access in your browser settings.",
        );
      } else if (event.error !== "no-speech" && event.error !== "aborted") {
        setPageError(`Voice error: ${event.error}`);
      }
      stopMic();
    };

    recognition.onend = () => {
      setIsListening(false);
      recognitionRef.current = null;
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch {
      stopMic();
    }
  }

  useEffect(() => {
    return () => {
      stopMic();
    };
  }, []);

  function startNewChat() {
    setActiveThreadId(null);
    setConversationId(null);
    setChatMessages([]);
    setChatInput("");
    setPageError("");
  }

  async function selectThread(thread: ChatThread) {
    if (chatBusy) return;
    setActiveThreadId(thread.id);
    setConversationId(thread.conversationId);
    setChatMessages(thread.messages);
    setChatInput("");

    if (thread.messages.length > 0 || !thread.conversationId) {
      return;
    }

    setChatBusy(true);
    try {
      const authToken = await getToken();
      if (!authToken) return;

      const data = await apiRequest<ConversationMessagesResponse>(
        `/api/chat/conversations/${encodeURIComponent(thread.conversationId)}/messages`,
        { token: authToken },
      );

      const loaded: ChatMessage[] = (data?.messages || []).map((m) => ({
        id: m.id,
        role: m.role === "user" ? "user" : "assistant",
        content: m.content,
        createdAt: m.created_at,
      }));

      setChatMessages(loaded);
      setChatThreads((prev) =>
        prev.map((t) =>
          t.id === thread.id ? { ...t, messages: loaded } : t,
        ),
      );
    } catch (error) {
      setPageError(errorMessage(error));
    } finally {
      setChatBusy(false);
    }
  }

  function deleteThread(threadId: string) {
    setChatThreads((prev) => prev.filter((t) => t.id !== threadId));
    if (activeThreadId === threadId) {
      startNewChat();
    }
  }

  async function sendChatMessage(overrideText?: string) {
    if (isListening) stopMic();
    const trimmed = (overrideText ?? chatInput).trim();
    if (!trimmed || chatBusy) return;

    if (!isSignedIn) {
      setPageError("Please sign in to chat with Twiggy Genie.");
      return;
    }

    if (trimmed.length > 10000) {
      setPageError("Please keep your message under 10,000 characters.");
      return;
    }

    const threadId = activeThreadId ?? crypto.randomUUID();
    if (!activeThreadId) setActiveThreadId(threadId);

    const userMsg: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: trimmed,
      createdAt: new Date().toISOString(),
    };

    const withUser = [...chatMessages, userMsg];
    setChatMessages(withUser);
    upsertThread(threadId, conversationId, withUser, trimmed);
    setChatInput("");
    setChatBusy(true);

    try {
      const authToken = await getToken();
      if (!authToken) {
        throw new Error(
          "Your session has expired. Please sign in again to continue.",
        );
      }

      const data = await apiRequest<ChatApiResponse>("/api/chat", {
        method: "POST",
        token: authToken,
        body: {
          message: trimmed,
          conversation_id: conversationId,
        },
      });

      if (!data || typeof data.message !== "string" || !data.message.trim()) {
        throw new Error(
          "Twiggy Genie returned an empty response. Please try again.",
        );
      }

      const nextConvId = data.conversation_id || conversationId;
      if (data.conversation_id) {
        setConversationId(data.conversation_id);
      }

      const assistantMsg: ChatMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: data.message,
        createdAt: new Date().toISOString(),
      };

      const withAssistant = [...withUser, assistantMsg];
      setChatMessages(withAssistant);
      upsertThread(threadId, nextConvId, withAssistant, trimmed);

      Promise.all([loadCart(), loadOrders(), loadConversations()]).catch(() => {});
    } catch (error) {
      const msg = errorMessage(error);
      const isAuthError = /401|expired|authentication|unauthorized/i.test(msg);

      const errorMsg: ChatMessage = {
        id: crypto.randomUUID(),
        role: "error",
        content: isAuthError
          ? "Your session expired. Please sign in again and resend your message."
          : msg || "Something went wrong. Please try again.",
        createdAt: new Date().toISOString(),
      };
      const withError = [...withUser, errorMsg];
      setChatMessages(withError);
      upsertThread(threadId, conversationId, withError, trimmed);
    } finally {
      setChatBusy(false);
    }
  }

  function showTab(tab: Tab) {
    setActiveTab(tab);
    setPageError("");
    setNotice("");
    setSelectedOrder(null);
    setSelectedRestaurant(null);
  }

  const pageTitle = {
    discover: selectedRestaurant ? selectedRestaurant.name : "Discover food",
    cart: "Your cart",
    orders: selectedOrder ? "Order details" : "Your orders",
    profile: "Your profile",
    genie: "Meet your Genie",
  }[activeTab];

  return (
    <main className="app-root">
      <header className="topbar">
        <button
          className="brand"
          onClick={() => showTab("discover")}
          aria-label="Twiggy Genie home"
        >
          <span className="brand-mark">T</span>
          <span className="brand-name">
            twiggy<span>genie</span>
          </span>
        </button>

        <nav className="desktop-nav" aria-label="Main navigation">
          <button
            className={activeTab === "discover" ? "nav-link active" : "nav-link"}
            onClick={() => showTab("discover")}
          >
            Discover
          </button>
          <button
            className={activeTab === "orders" ? "nav-link active" : "nav-link"}
            onClick={() => showTab("orders")}
          >
            Orders
          </button>
          <button
            className={activeTab === "genie" ? "nav-link active" : "nav-link"}
            onClick={() => showTab("genie")}
          >
            AI Genie <span className="soon-dot" />
          </button>
        </nav>

        <div className="topbar-actions">
          <button
            className="cart-top-button"
            onClick={() => showTab("cart")}
            aria-label={`Cart with ${cartCount} items`}
          >
            <span>Bag</span>
            <span className="cart-count">{cartCount}</span>
          </button>

          {isLoaded && !isSignedIn && (
            <>
              <SignInButton mode="modal">
                <button className="sign-in-button">Sign in</button>
              </SignInButton>

              <SignUpButton mode="modal">
                <button className="sign-up-button">Get started</button>
              </SignUpButton>
            </>
          )}

          {isLoaded && isSignedIn && (
            <>
              <button
                className="profile-shortcut"
                onClick={() => showTab("profile")}
              >
                Profile
              </button>
              <UserButton />
            </>
          )}
        </div>
      </header>

      <div className="mobile-nav">
        {(
          [
            ["discover", "Explore"],
            ["cart", `Cart${cartCount ? ` (${cartCount})` : ""}`],
            ["orders", "Orders"],
            ["profile", "Profile"],
            ["genie", "Genie"],
          ] as const
        ).map(([tab, label]) => (
          <button
            key={tab}
            className={
              activeTab === tab ? "mobile-nav-item active" : "mobile-nav-item"
            }
            onClick={() => showTab(tab)}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="page-container">
        <div className="page-heading">
          <div>
            <div className="eyebrow">A little joy, delivered.</div>
            <h1>{pageTitle}</h1>
          </div>

          <div className="heading-note">
            <span className="heading-sparkle">✳</span>
            Good food. Good mood.
          </div>
        </div>

        {(pageError || notice) && (() => {
          const isError = Boolean(pageError);
          const message = isError ? pageError : notice;
          const isRestaurantMismatch =
            isError &&
            /different restaurant|another restaurant|one restaurant|clear.*cart|single restaurant/i.test(
              message,
            );

          const dismissModal = () => {
            setPageError("");
            setNotice("");
          };

          return (
            <div
              role={isError ? "alertdialog" : "dialog"}
              aria-modal="true"
              aria-labelledby="status-modal-title"
              onClick={dismissModal}
              style={{
                position: "fixed",
                inset: 0,
                zIndex: 1000,
                backgroundColor: "rgba(24, 16, 10, 0.48)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                padding: "1rem",
              }}
            >
              <div
                onClick={(event) => event.stopPropagation()}
                style={{
                  width: "100%",
                  maxWidth: "420px",
                  backgroundColor: "#fffaf3",
                  border: isError ? "1px solid #f5c2b8" : "1px solid #cfe7d4",
                  borderRadius: "20px",
                  padding: "1.5rem",
                  boxShadow: "0 20px 50px rgba(24, 16, 10, 0.22)",
                  textAlign: "center",
                }}
              >
                <div
                  style={{
                    width: "52px",
                    height: "52px",
                    borderRadius: "999px",
                    margin: "0 auto 0.75rem",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: "1.5rem",
                    backgroundColor: isError ? "#fdece8" : "#eaf7ed",
                    color: isError ? "#c0392b" : "#1f7a3d",
                  }}
                >
                  {isRestaurantMismatch ? "🍽️" : isError ? "⚠️" : "✅"}
                </div>
                <h3
                  id="status-modal-title"
                  style={{
                    margin: "0 0 1.25rem",
                    fontSize: "1.2rem",
                    lineHeight: 1.4,
                    color: "#2b1c11",
                  }}
                >
                  {message}
                </h3>
                <button
                  type="button"
                  className="button button-orange"
                  onClick={dismissModal}
                  style={{ width: "100%", justifyContent: "center" }}
                >
                  Close
                </button>
              </div>
            </div>
          );
        })()}

        {!isLoaded && (
          <div className="loading-state">Loading Twiggy Genie...</div>
        )}

        {isLoaded && !isSignedIn && (
          <section className="welcome-card">
            <div className="welcome-copy">
              <div className="eyebrow light">YOUR FOOD, YOUR WAY</div>
              <h2>
                Cravings have a
                <br />
                new best friend<span>.</span>
              </h2>
              <p>
                Discover local favourites, find something delicious and get your
                next meal sorted.
              </p>
              <div className="welcome-actions">
                <SignUpButton mode="modal">
                  <button className="button button-light">
                    Create your account <span>↗</span>
                  </button>
                </SignUpButton>
                <SignInButton mode="modal">
                  <button className="button button-outline-light">
                    I already have an account
                  </button>
                </SignInButton>
              </div>
            </div>
            <div className="welcome-art" aria-hidden="true">
              <div className="welcome-orbit orbit-one" />
              <div className="welcome-orbit orbit-two" />
              <div className="welcome-food">🍜</div>
              <span className="floating-food food-one">🥑</span>
              <span className="floating-food food-two">🍋</span>
              <span className="floating-food food-three">🌶️</span>
              <span className="floating-label">made with a little magic ✦</span>
            </div>
          </section>
        )}

        {isLoaded && isSignedIn && (
          <>
            {activeTab === "discover" && (
              <>
                {!selectedRestaurant ? (
                  <>
                    <section className="hero-card">
                      <div className="hero-copy">
                        <div className="eyebrow light">THE MENU IS YOURS</div>
                        <h2>
                          Hungry?
                          <br />
                          Let&apos;s make it <em>happen.</em>
                        </h2>
                        <p>
                          From comfort classics to new discoveries, your next
                          favourite meal is just around the corner.
                        </p>
                        <button
                          className="button button-light"
                          onClick={() => {
                            const input = document.getElementById(
                              "restaurant-search-input",
                            );
                            input?.scrollIntoView({
                              behavior: "smooth",
                              block: "center",
                            });
                            input?.focus();
                          }}
                        >
                          Explore restaurants <span>↓</span>
                        </button>
                      </div>
                      <div className="hero-art" aria-hidden="true">
                        <div className="hero-circle" />
                        <div className="hero-plate">🥙</div>
                        <span className="hero-floating hero-float-one">✦</span>
                        <span className="hero-floating hero-float-two">✳</span>
                        <span className="hero-caption">
                          fresh picks, happy bites
                        </span>
                      </div>
                    </section>

                    <section className="search-section" id="restaurant-search">
                    <div className="section-heading">
                      <div>
                        <div className="eyebrow">FIND YOUR NEXT FAVOURITE</div>
                        <h2>What are you in the mood for?</h2>
                      </div>
                      <span className="muted-text">
                        {totalMatchingRestaurants} matching restaurants
                      </span>
                    </div>

                    <div className="search-controls">
                      <label className="search-box">
                        <span>⌕</span>
                        <input
                          id="restaurant-search-input"
                          value={search}
                          onChange={(event) => setSearch(event.target.value)}
                          placeholder="Search restaurants on this page..."
                        />
                      </label>
                      <button
                        type="button"
                        className="text-button"
                        onClick={clearAllFilters}
                      >
                        Clear filters
                      </button>
                    </div>

                    <div
                      style={{
                        display: "grid",
                        gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
                        gap: "0.75rem",
                        marginTop: "0.85rem",
                      }}
                    >
                      <details
                        style={{
                          border: "1px solid #e6d8c8",
                          borderRadius: "12px",
                          backgroundColor: "#ffffff",
                          padding: "0.55rem 0.85rem",
                        }}
                      >
                        <summary style={{ cursor: "pointer", fontSize: "0.9rem", color: "#2b1c11" }}>
                          City{cityFilter ? `: ${cityFilter}` : ""}
                        </summary>
                        <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem", marginTop: "0.5rem" }}>
                          {filterOptions.cities.map((city) => (
                            <label key={city} style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.85rem", cursor: "pointer" }}>
                              <input
                                type="checkbox"
                                checked={cityFilter === city}
                                onChange={() => {
                                  setRestaurants([]);
                                  setCurrentPage(1);
                                  setCityFilter(cityFilter === city ? "" : city);
                                }}
                              />
                              {city}
                            </label>
                          ))}
                        </div>
                      </details>

                      <details
                        style={{
                          border: "1px solid #e6d8c8",
                          borderRadius: "12px",
                          backgroundColor: "#ffffff",
                          padding: "0.55rem 0.85rem",
                        }}
                      >
                        <summary style={{ cursor: "pointer", fontSize: "0.9rem", color: "#2b1c11" }}>
                          Cuisine{cuisineFilter ? `: ${cuisineFilter}` : ""}
                        </summary>
                        <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem", marginTop: "0.5rem" }}>
                          {filterOptions.cuisines.map((cuisine) => (
                            <label key={cuisine} style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.85rem", cursor: "pointer" }}>
                              <input
                                type="checkbox"
                                checked={cuisineFilter === cuisine}
                                onChange={() => {
                                  setRestaurants([]);
                                  setCurrentPage(1);
                                  setCuisineFilter(cuisineFilter === cuisine ? "" : cuisine);
                                }}
                              />
                              {cuisine}
                            </label>
                          ))}
                        </div>
                      </details>

                      <details
                        style={{
                          border: "1px solid #e6d8c8",
                          borderRadius: "12px",
                          backgroundColor: "#ffffff",
                          padding: "0.55rem 0.85rem",
                        }}
                      >
                        <summary style={{ cursor: "pointer", fontSize: "0.9rem", color: "#2b1c11" }}>
                          Price band{priceBandFilter ? `: ${"₹".repeat(Number(priceBandFilter))}` : ""}
                        </summary>
                        <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem", marginTop: "0.5rem" }}>
                          {filterOptions.price_bands.map((band) => {
                            const bandStr = String(band);
                            return (
                              <label key={band} style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.85rem", cursor: "pointer" }}>
                                <input
                                  type="checkbox"
                                  checked={priceBandFilter === bandStr}
                                  onChange={() => {
                                    setRestaurants([]);
                                    setCurrentPage(1);
                                    setPriceBandFilter(priceBandFilter === bandStr ? "" : bandStr);
                                  }}
                                />
                                {"₹".repeat(band)} (Band {band})
                              </label>
                            );
                          })}
                        </div>
                      </details>

                      <details
                        style={{
                          border: "1px solid #e6d8c8",
                          borderRadius: "12px",
                          backgroundColor: "#ffffff",
                          padding: "0.55rem 0.85rem",
                        }}
                      >
                        <summary style={{ cursor: "pointer", fontSize: "0.9rem", color: "#2b1c11" }}>
                          Min rating{minRatingFilter ? `: ${minRatingFilter}+ ★` : ""}
                        </summary>
                        <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem", marginTop: "0.5rem" }}>
                          {["4.5", "4.0", "3.5"].map((rating) => (
                            <label key={rating} style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.85rem", cursor: "pointer" }}>
                              <input
                                type="checkbox"
                                checked={minRatingFilter === rating}
                                onChange={() => {
                                  setRestaurants([]);
                                  setCurrentPage(1);
                                  setMinRatingFilter(minRatingFilter === rating ? "" : rating);
                                }}
                              />
                              {rating}+ ★
                            </label>
                          ))}
                        </div>
                      </details>

                      <label
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: "0.5rem",
                          border: "1px solid #e6d8c8",
                          borderRadius: "12px",
                          backgroundColor: "#ffffff",
                          padding: "0.55rem 0.85rem",
                          fontSize: "0.9rem",
                          color: "#2b1c11",
                          cursor: "pointer",
                        }}
                      >
                        <input
                          type="checkbox"
                          checked={openOnlyFilter}
                          onChange={(event) => {
                            setRestaurants([]);
                            setCurrentPage(1);
                            setOpenOnlyFilter(event.target.checked);
                          }}
                        />
                        Open now only
                      </label>
                    </div>
                  </section>

                    <section className="restaurant-section">
                      <div className="section-heading">
                        <div>
                          <div className="eyebrow">THE GOOD STUFF</div>
                          <h2>Restaurants to love</h2>
                        </div>
                      </div>

                      <div className="restaurant-grid">
                        {filteredRestaurants.map((restaurant, index) => (
                          <button
                            className="restaurant-card"
                            key={restaurant.id}
                            onClick={() => openRestaurant(restaurant)}
                          >
                            <RestaurantVisual index={index} />
                            <div className="restaurant-card-body">
                              <div className="restaurant-card-top">
                                <h3>{restaurant.name}</h3>
                                <span className="rating">
                                  ★ {restaurant.rating ?? "—"}
                                </span>
                              </div>
                              <p className="restaurant-meta">
                              {restaurant.cuisine || "Various cuisines"}
                              {restaurant.city ? ` · ${restaurant.city}` : ""}
                            </p>
                            {formatOpenHours(restaurant.open_hours) && (
                              <p
                                className="restaurant-meta"
                                style={{ marginTop: "0.2rem", fontSize: "0.82rem" }}
                              >
                                Hours: {formatOpenHours(restaurant.open_hours)}
                              </p>
                            )}
                            <div className="restaurant-card-bottom">
                              <span className="price-band">
                                {restaurant.price_band || "Explore menu"}
                              </span>
                              <span
                                className={
                                  isRestaurantOpenNow(restaurant)
                                    ? "open-label"
                                    : "closed-label"
                                }
                              >
                                {isRestaurantOpenNow(restaurant)
                                  ? "Open now"
                                  : "Currently closed"}
                              </span>
                            </div>
                            </div>
                          </button>
                        ))}
                      </div>

                      {!restaurantsLoading && totalMatchingRestaurants > 0 && totalPages > 1 && (
                      <nav
                        aria-label="Restaurant pagination"
                        style={{
                          display: "flex",
                          flexWrap: "wrap",
                          alignItems: "center",
                          justifyContent: "center",
                          gap: "0.45rem",
                          marginTop: "1.75rem",
                        }}
                      >
                        <button
                          type="button"
                          className="text-button"
                          disabled={currentPage <= 1}
                          onClick={() => changePage(currentPage - 1)}
                          style={{
                            padding: "0.45rem 0.85rem",
                            borderRadius: "10px",
                            border: "1px solid #e6d8c8",
                            backgroundColor: "#ffffff",
                            opacity: currentPage <= 1 ? 0.45 : 1,
                            cursor: currentPage <= 1 ? "not-allowed" : "pointer",
                          }}
                        >
                          ← Previous
                        </button>

                        {Array.from({ length: totalPages }, (_, index) => index + 1).map(
                          (pageNum) => {
                            const isActive = pageNum === currentPage;
                            return (
                              <button
                                key={pageNum}
                                type="button"
                                aria-current={isActive ? "page" : undefined}
                                onClick={() => changePage(pageNum)}
                                style={{
                                  minWidth: "2.25rem",
                                  height: "2.25rem",
                                  padding: "0 0.6rem",
                                  borderRadius: "10px",
                                  border: isActive
                                    ? "1px solid #f97316"
                                    : "1px solid #e6d8c8",
                                  backgroundColor: isActive ? "#f97316" : "#ffffff",
                                  color: isActive ? "#ffffff" : "#2b1c11",
                                  fontWeight: isActive ? 700 : 500,
                                  cursor: "pointer",
                                }}
                              >
                                {pageNum}
                              </button>
                            );
                          },
                        )}

                        <button
                          type="button"
                          className="text-button"
                          disabled={currentPage >= totalPages}
                          onClick={() => changePage(currentPage + 1)}
                          style={{
                            padding: "0.45rem 0.85rem",
                            borderRadius: "10px",
                            border: "1px solid #e6d8c8",
                            backgroundColor: "#ffffff",
                            opacity: currentPage >= totalPages ? 0.45 : 1,
                            cursor: currentPage >= totalPages ? "not-allowed" : "pointer",
                          }}
                        >
                          Next →
                        </button>
                      </nav>
                    )}
                    
                    </section>
                  </>
                ) : (
                  <section className="menu-section">
                    <button
                      className="back-button"
                      onClick={() => {
                        setSelectedRestaurant(null);
                        setDishes([]);
                      }}
                    >
                      ← Back to restaurants
                    </button>

                    <div className="menu-intro">
                    <div>
                      <div className="eyebrow">
                        {selectedRestaurant.cuisine || "RESTAURANT MENU"}
                      </div>
                      <h2>{selectedRestaurant.name}</h2>
                      <p>{selectedRestaurant.description || selectedRestaurant.city}</p>
                      <p
                        className="restaurant-meta"
                        style={{ marginTop: "0.35rem", fontSize: "0.88rem" }}
                      >
                        <span
                          className={
                            isRestaurantOpenNow(selectedRestaurant)
                              ? "open-label"
                              : "closed-label"
                          }
                        >
                          {isRestaurantOpenNow(selectedRestaurant)
                            ? "Open now"
                            : "Currently closed"}
                        </span>
                        {formatOpenHours(selectedRestaurant.open_hours)
                          ? ` · ${formatOpenHours(selectedRestaurant.open_hours)}`
                          : ""}
                      </p>
                    </div>
                    <div className="menu-rating">
                      ★ {selectedRestaurant.rating ?? "—"}
                    </div>
                  </div>

                    <div
                      className="menu-filter-row"
                      style={{ flexWrap: "wrap", gap: "0.75rem", alignItems: "center" }}
                    >
                      <h3>Explore the menu</h3>
                      <div
                        style={{
                          display: "flex",
                          flexWrap: "wrap",
                          alignItems: "center",
                          gap: "0.5rem",
                        }}
                      >
                        <select
                          value={vegFilter}
                          onChange={(event) => setVegFilter(event.target.value)}
                          aria-label="Filter dishes by food type"
                        >
                          <option value="all">All types</option>
                          <option value="veg">Vegetarian</option>
                          <option value="egg">Contains egg</option>
                          <option value="nonveg">Non-vegetarian</option>
                        </select>

                        <select
                          value={dishSpiceFilter}
                          onChange={(event) => setDishSpiceFilter(event.target.value)}
                          aria-label="Filter dishes by spice level"
                        >
                          <option value="all">Any spice</option>
                          {SPICE_FILTER_OPTIONS.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>

                        <select
                          value={dishRatingFilter}
                          onChange={(event) => setDishRatingFilter(event.target.value)}
                          aria-label="Filter dishes by minimum rating"
                        >
                          <option value="all">Any rating</option>
                          {DISH_RATING_OPTIONS.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>

                        <FilterDropdown
                          label="Avoid allergens"
                          valueLabel={
                            excludedDishAllergens.length
                              ? `${excludedDishAllergens.length} selected`
                              : undefined
                          }
                          active={excludedDishAllergens.length > 0}
                        >
                          {ALLERGEN_OPTIONS.map((opt) => {
                            const checked = excludedDishAllergens.includes(opt.value);
                            return (
                              <label
                                key={opt.value}
                                style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.86rem", cursor: "pointer", color: "#2b1c11" }}
                              >
                                <input
                                  type="checkbox"
                                  checked={checked}
                                  onChange={() =>
                                    setExcludedDishAllergens((prev) =>
                                      checked
                                        ? prev.filter((item) => item !== opt.value)
                                        : [...prev, opt.value],
                                    )
                                  }
                                />
                                {opt.label}
                              </label>
                            );
                          })}
                        </FilterDropdown>

                        <label
                          style={{
                            display: "inline-flex",
                            alignItems: "center",
                            gap: "0.4rem",
                            padding: "0.4rem 0.85rem",
                            borderRadius: "999px",
                            border: jainOnlyFilter ? "1px solid #f97316" : "1px solid #e6d8c8",
                            backgroundColor: jainOnlyFilter ? "#fff1e4" : "#ffffff",
                            color: jainOnlyFilter ? "#c2410c" : "#2b1c11",
                            fontSize: "0.85rem",
                            fontWeight: jainOnlyFilter ? 600 : 500,
                            cursor: "pointer",
                            whiteSpace: "nowrap",
                          }}
                        >
                          <input
                            type="checkbox"
                            checked={jainOnlyFilter}
                            onChange={(event) => setJainOnlyFilter(event.target.checked)}
                          />
                          Jain friendly
                        </label>
                      </div>
                    </div>

                    {loading && (
                      <div className="loading-state">Loading menu...</div>
                    )}

                    {!loading && filteredDishes.length === 0 && (
                      <div className="empty-state">
                        <span>🥢</span>
                        <h3>No dishes to show</h3>
                        <p>There are no matching dishes in this menu.</p>
                      </div>
                    )}

                    <div className="dish-list">
                      {filteredDishes.map((dish) => (
                        <article className="dish-card" key={dish.id}>
                          <div className="dish-icon">
                            {dish.veg_type === "nonveg"
                              ? "🍗"
                              : dish.veg_type === "egg"
                                ? "🍳"
                                : "🥬"}
                          </div>
                          <div className="dish-info">
                            <div className="dish-title-row">
                              <h3>{dish.name}</h3>
                              <span
                                className={`food-type ${dish.veg_type || "unknown"}`}
                              >
                                {dish.veg_type || "Unspecified"}
                              </span>
                            </div>
                            <p>
                            {dish.prep_minutes
                              ? `${dish.prep_minutes} min preparation`
                              : "Made fresh"}
                            {dish.jain_friendly ? " · Jain friendly" : ""}
                          </p>
                          <p
                            style={{
                              fontSize: "0.8rem",
                              color:
                                Array.isArray(dish.allergens) && dish.allergens.length > 0
                                  ? "#9a3412"
                                  : "#8a7563",
                              marginTop: "0.2rem",
                            }}
                          >
                            {formatDishAllergenInfo(dish)}
                          </p>
                          <div className="dish-bottom">
                              <strong>{money(dish.price)}</strong>
                              {dish.spice_level !== undefined && (
                                <span className="spice-level">
                                  🌶️ Spice {dish.spice_level}/5
                                </span>
                              )}
                            </div>
                          </div>
                          <button
                            className="add-button"
                            disabled={loading || dish.is_available === false}
                            onClick={() => addToCart(dish)}
                          >
                            {dish.is_available === false
                              ? "Unavailable"
                              : "+ Add"}
                          </button>
                        </article>
                      ))}
                    </div>
                  </section>
                )}
              </>
            )}

            {activeTab === "cart" && (
              <section className="content-panel">
                <div className="panel-heading">
                  <div>
                    <div className="eyebrow">READY WHEN YOU ARE</div>
                    <h2>Your delicious picks</h2>
                  </div>
                  {cart?.items?.length ? (
                    <button
                      className="text-button danger-text"
                      onClick={clearCart}
                      disabled={loading}
                    >
                      Clear cart
                    </button>
                  ) : null}
                </div>

                {!cart?.items?.length ? (
                  <div className="empty-state">
                    <span>🛍️</span>
                    <h3>Your cart is taking a little break</h3>
                    <p>Find something delicious and add it here.</p>
                    <button
                      className="button button-orange"
                      onClick={() => showTab("discover")}
                    >
                      Explore restaurants <span>↗</span>
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="cart-restaurant-label">
                      Ordering from{" "}
                      <strong>{cart.restaurant_name || "Your restaurant"}</strong>
                    </div>

                    <div className="cart-items">
                      {cart.items.map((item) => (
                        <div className="cart-item" key={item.id}>
                          <div className="cart-item-icon">🍽️</div>
                          <div className="cart-item-info">
                            <h3>{item.dish_name}</h3>
                            <p>{money(item.unit_price)} each</p>
                          </div>
                          <div className="quantity-control">
                            <button
                              disabled={loading}
                              aria-label={`Decrease ${item.dish_name} quantity`}
                              onClick={() =>
                                updateCartItem(item, Number(item.quantity) - 1)
                              }
                            >
                              −
                            </button>
                            <span>{item.quantity}</span>
                            <button
                              disabled={loading}
                              aria-label={`Increase ${item.dish_name} quantity`}
                              onClick={() =>
                                updateCartItem(item, Number(item.quantity) + 1)
                              }
                            >
                              +
                            </button>
                          </div>
                          <strong className="cart-line-total">
                            {money(item.line_total)}
                          </strong>
                        </div>
                      ))}
                    </div>

                    <div className="checkout-panel">
                      <div className="checkout-summary">
                        <span>Subtotal</span>
                        <strong>{money(cart.subtotal)}</strong>
                      </div>
                      <p className="checkout-note">
                        Delivery fee and final amount are confirmed by the
                        backend.
                      </p>
                      <label className="field-label" htmlFor="checkout-address">
                        Delivery address
                      </label>
                      <textarea
                        id="checkout-address"
                        value={checkoutAddress}
                        onChange={(event) =>
                          setCheckoutAddress(event.target.value)
                        }
                        placeholder={
                          profile.delivery_address ||
                          "Enter your complete delivery address"
                        }
                        rows={3}
                      />
                      <button
                        className="button button-orange checkout-button"
                        onClick={checkout}
                        disabled={orderBusy || loading}
                      >
                        {orderBusy ? "Placing order..." : "Place order"}
                        <span>↗</span>
                      </button>
                    </div>
                  </>
                )}
              </section>
            )}

            {activeTab === "orders" && (
              <section className="content-panel">
                {selectedOrder ? (
                  <>
                    <button
                      className="back-button"
                      onClick={() => setSelectedOrder(null)}
                    >
                      ← Back to orders
                    </button>
                    <div className="panel-heading">
                      <div>
                        <div className="eyebrow">ORDER DETAILS</div>
                        <h2>Order #{selectedOrder.id?.slice(0, 8)}</h2>
                      </div>
                      <span className="status-pill">
                        {prettyStatus(selectedOrder.status)}
                      </span>
                    </div>

                    <div className="order-detail-card">
                      <h3>Items</h3>
                      {(selectedOrder.items || []).map((item, index) => (
                        <div className="order-item-row" key={item.id || index}>
                          <span>
                            {item.dish_name} × {item.quantity}
                          </span>
                          <strong>{money(item.line_total)}</strong>
                        </div>
                      ))}
                      <div className="order-total-row">
                        <span>Total</span>
                        <strong>{money(selectedOrder.total_amount)}</strong>
                      </div>
                      <div className="order-address">
                        <strong>Delivery address</strong>
                        <p>
                          {selectedOrder.delivery_address || "Not available"}
                        </p>
                      </div>
                    </div>

                    <div className="timeline">
                    <h3>Order progress</h3>
                    {selectedOrder.estimated_delivery_minutes ? (
                      <p
                        className="restaurant-meta"
                        style={{ marginTop: "-0.25rem", marginBottom: "0.75rem" }}
                      >
                        Estimated delivery: {selectedOrder.estimated_delivery_minutes} min
                      </p>
                    ) : null}

                    {normalizeOrderStatus(selectedOrder.status) === "cancelled" ? (
                      <div
                        style={{
                          padding: "0.85rem 1rem",
                          borderRadius: "12px",
                          backgroundColor: "#fdece8",
                          border: "1px solid #f5c2b8",
                          color: "#9a2c1d",
                          marginBottom: "1rem",
                          fontWeight: 500,
                        }}
                      >
                        Cancelled — this order will not be fulfilled.
                      </div>
                    ) : (
                      <div
                        style={{
                          display: "grid",
                          gridTemplateColumns: "repeat(auto-fit, minmax(110px, 1fr))",
                          gap: "0.5rem",
                          marginBottom: "1.25rem",
                        }}
                      >
                        {ORDER_PROGRESSION_STEPS.map((stepKey, idx) => {
                          const currentIndex = ORDER_PROGRESSION_STEPS.indexOf(
                            normalizeOrderStatus(selectedOrder.status) as (typeof ORDER_PROGRESSION_STEPS)[number],
                          );
                          const isCompleted = currentIndex !== -1 && idx < currentIndex;
                          const isCurrent = idx === currentIndex;

                          return (
                            <div
                              key={stepKey}
                              style={{
                                padding: "0.55rem 0.65rem",
                                borderRadius: "10px",
                                fontSize: "0.8rem",
                                textAlign: "center",
                                border: isCurrent
                                  ? "1px solid #f97316"
                                  : isCompleted
                                    ? "1px solid #f2c9a0"
                                    : "1px solid #e6d8c8",
                                backgroundColor: isCurrent
                                  ? "#fff1e4"
                                  : isCompleted
                                    ? "#fffaf3"
                                    : "#faf8f5",
                                color: isCurrent
                                  ? "#c2410c"
                                  : isCompleted
                                    ? "#7c3f00"
                                    : "#8a7563",
                                fontWeight: isCurrent ? 700 : isCompleted ? 600 : 400,
                              }}
                            >
                              {isCompleted ? "✓ " : ""}
                              {prettyStatus(stepKey)}
                            </div>
                          );
                        })}
                      </div>
                    )}

                    {selectedOrder.status_history?.length ? (
                      <>
                        <h3>Order timeline</h3>
                        {selectedOrder.status_history.map((entry, index) => {
                          const statusValue = entry.new_status ?? entry.status;
                          return (
                            <div
                              className="timeline-item"
                              key={`${statusValue || "entry"}-${entry.created_at || index}`}
                            >
                              <span className="timeline-dot" />
                              <div>
                                <strong>{prettyStatus(statusValue)}</strong>
                                <p>{formatOrderTimestamp(entry.created_at)}</p>
                              </div>
                            </div>
                          );
                        })}
                      </>
                    ) : null}
                  </div>

                    {["placed", "pending", "confirmed"].includes(
                    normalizeOrderStatus(selectedOrder.status),
                    ) && (
                      <button
                        className="button button-danger"
                        disabled={loading}
                        onClick={() => cancelOrder(selectedOrder)}
                      >
                        Cancel order
                      </button>
                    )}
                  </>
                ) : (
                  <>
                    <div className="panel-heading">
                      <div>
                        <div className="eyebrow">THE FOOD MEMORIES</div>
                        <h2>Your order history</h2>
                      </div>
                      <button
                        className="text-button"
                        onClick={() =>
                          loadOrders().catch((error) =>
                            setPageError(errorMessage(error)),
                          )
                        }
                      >
                        ↻ Refresh
                      </button>
                    </div>

                    {orders.length === 0 ? (
                      <div className="empty-state">
                        <span>📦</span>
                        <h3>No orders just yet</h3>
                        <p>
                          Your next delicious discovery could be right around
                          the corner.
                        </p>
                        <button
                          className="button button-orange"
                          onClick={() => showTab("discover")}
                        >
                          Find food
                        </button>
                      </div>
                    ) : (
                      <div className="orders-list">
                        {orders.map((order) => (
                          <button
                            className="order-card"
                            key={order.id}
                            onClick={() => openOrder(order)}
                          >
                            <div className="order-card-icon">🥡</div>
                            <div className="order-card-main">
                              <strong>Order #{order.id?.slice(0, 8)}</strong>
                              <span>
                                {order.created_at
                                  ? new Date(order.created_at).toLocaleString()
                                  : "Date unavailable"}
                              </span>
                            </div>
                            <div className="order-card-end">
                              <strong>
                                {money(order.total_amount ?? order.subtotal)}
                              </strong>
                              <span className="status-pill">
                                {prettyStatus(order.status)}
                              </span>
                            </div>
                            <span className="order-arrow">↗</span>
                          </button>
                        ))}
                      </div>
                    )}
                  </>
                )}
              </section>
            )}

            {activeTab === "profile" && (
              <section className="content-panel profile-panel">
                <div className="panel-heading">
                  <div>
                    <div className="eyebrow">MAKE IT YOURS</div>
                    <h2>Your food preferences</h2>
                    <p className="panel-subtitle">
                      Help Twiggy Genie understand what you love and what to
                      avoid.
                    </p>
                  </div>
                </div>

                <div className="profile-form">
                  <div className="form-section-title">Your preferences</div>

                  <label className="field-label" htmlFor="dietary">
                  Dietary preferences
                </label>
                <MultiSelectDropdown
                  id="dietary"
                  options={DIETARY_OPTIONS}
                  selected={dietarySelected}
                  placeholder="Select dietary preferences"
                  onChange={setDietarySelected}
                />

                <label className="field-label" htmlFor="allergens">
                  Allergens to avoid
                </label>
                <MultiSelectDropdown
                  id="allergens"
                  options={ALLERGEN_OPTIONS}
                  selected={allergenSelected}
                  placeholder="Select allergens to avoid"
                  onChange={setAllergenSelected}
                />

                <label className="field-label" htmlFor="additional">
                  Additional preferences
                </label>
                <MultiSelectDropdown
                  id="additional"
                  options={ADDITIONAL_PREF_OPTIONS}
                  selected={additionalSelected}
                  placeholder="Select additional preferences"
                  onChange={setAdditionalSelected}
                />
                <p className="field-hint">
                  Any other saved preference keys are preserved automatically.
                </p>

                  <div className="form-section-title">Delivery details</div>

                  <label className="field-label" htmlFor="profile-city">
                    City
                  </label>
                  <input
                    id="profile-city"
                    value={profileCity}
                    onChange={(event) => setProfileCity(event.target.value)}
                    placeholder="Your city"
                  />

                  <label className="field-label" htmlFor="profile-address">
                    Default delivery address
                  </label>
                  <textarea
                    id="profile-address"
                    rows={3}
                    value={profileAddress}
                    onChange={(event) => setProfileAddress(event.target.value)}
                    placeholder="Your complete delivery address"
                  />

                  <div className="form-section-title">Budget preferences</div>
                  <div className="budget-grid">
                    <div>
                      <label className="field-label" htmlFor="budget-min">
                        Minimum budget (₹)
                      </label>
                      <input
                        id="budget-min"
                        type="number"
                        min="0"
                        step="1"
                        value={budgetMin}
                        onChange={(event) => setBudgetMin(event.target.value)}
                        placeholder="Optional"
                      />
                    </div>
                    <div>
                      <label className="field-label" htmlFor="budget-max">
                        Maximum budget (₹)
                      </label>
                      <input
                        id="budget-max"
                        type="number"
                        min="0"
                        step="1"
                        value={budgetMax}
                        onChange={(event) => setBudgetMax(event.target.value)}
                        placeholder="Optional"
                      />
                    </div>
                  </div>

                  <button
                    className="button button-orange save-profile-button"
                    onClick={saveProfile}
                    disabled={loading}
                  >
                    {loading ? "Saving..." : "Save preferences"}
                    <span>↗</span>
                  </button>
                </div>
              </section>
            )}

            {activeTab === "genie" && (
              <section
                style={{
                  display: "flex",
                  width: "100%",
                  height: "calc(100vh - 210px)",
                  minHeight: "600px",
                  borderRadius: "24px",
                  overflow: "hidden",
                  border: "1px solid #ecdcc8",
                  boxShadow: "0 18px 45px rgba(43, 28, 17, 0.08)",
                  backgroundColor: "#fffaf3",
                }}
              >
                {/* Collapsible Sidebar */}
                <aside
                  style={{
                    width: chatSidebarOpen ? "270px" : "0px",
                    minWidth: chatSidebarOpen ? "270px" : "0px",
                    opacity: chatSidebarOpen ? 1 : 0,
                    overflow: "hidden",
                    transition: "all 0.22s ease",
                    display: "flex",
                    flexDirection: "column",
                    borderRight: chatSidebarOpen ? "1px solid #ecdcc8" : "none",
                    background:
                      "linear-gradient(180deg, #fff5e9 0%, #fffaf3 100%)",
                  }}
                >
                  <div
                    style={{
                      padding: "1rem",
                      borderBottom: "1px solid #f0e1cf",
                      display: "flex",
                      flexDirection: "column",
                      gap: "0.65rem",
                    }}
                  >
                    <button
                      type="button"
                      className="button button-orange"
                      onClick={startNewChat}
                      disabled={chatBusy}
                      style={{
                        width: "100%",
                        justifyContent: "center",
                        padding: "0.65rem 0.9rem",
                        fontSize: "0.9rem",
                      }}
                    >
                      + New Chat
                    </button>
                  </div>

                  <div
                    style={{
                      flex: 1,
                      overflowY: "auto",
                      padding: "0.75rem",
                      display: "flex",
                      flexDirection: "column",
                      gap: "0.4rem",
                    }}
                  >
                    <div
                      style={{
                        fontSize: "0.72rem",
                        fontWeight: 700,
                        letterSpacing: "0.06em",
                        textTransform: "uppercase",
                        color: "#9a7f68",
                        padding: "0.25rem 0.45rem",
                      }}
                    >
                      Recent chats
                    </div>

                    {chatThreads.length === 0 ? (
                      <div
                        style={{
                          fontSize: "0.85rem",
                          color: "#9a7f68",
                          padding: "0.6rem 0.5rem",
                          lineHeight: 1.45,
                        }}
                      >
                        Your conversations will appear here.
                      </div>
                    ) : (
                      chatThreads.map((thread) => {
                        const isActive = thread.id === activeThreadId;
                        return (
                          <div
                            key={thread.id}
                            onClick={() => selectThread(thread)}
                            style={{
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "space-between",
                              gap: "0.4rem",
                              padding: "0.6rem 0.7rem",
                              borderRadius: "12px",
                              cursor: "pointer",
                              backgroundColor: isActive ? "#ffe9d2" : "transparent",
                              border: isActive
                                ? "1px solid #f5c18e"
                                : "1px solid transparent",
                              color: isActive ? "#9a3412" : "#3f2c1d",
                              fontSize: "0.86rem",
                              fontWeight: isActive ? 600 : 500,
                            }}
                          >
                            <span
                              style={{
                                overflow: "hidden",
                                textOverflow: "ellipsis",
                                whiteSpace: "nowrap",
                                flex: 1,
                              }}
                            >
                              {thread.title}
                            </span>
                            <button
                              type="button"
                              aria-label="Delete chat"
                              onClick={(event) => {
                                event.stopPropagation();
                                deleteThread(thread.id);
                              }}
                              style={{
                                border: "none",
                                background: "transparent",
                                color: "#9a7f68",
                                cursor: "pointer",
                                fontSize: "0.95rem",
                                padding: "0 0.2rem",
                              }}
                            >
                              ×
                            </button>
                          </div>
                        );
                      })
                    )}
                  </div>
                </aside>

                {/* Main Chat Area */}
                <div
                  style={{
                    flex: 1,
                    minWidth: 0,
                    display: "flex",
                    flexDirection: "column",
                    backgroundImage:
                      "radial-gradient(circle at 15% 15%, rgba(249, 115, 22, 0.08), transparent 40%), radial-gradient(circle at 85% 80%, rgba(251, 191, 36, 0.1), transparent 42%), radial-gradient(rgba(154, 114, 78, 0.11) 1px, transparent 1px)",
                    backgroundSize: "100% 100%, 100% 100%, 22px 22px",
                    backgroundColor: "#fffdf9",
                  }}
                >
                  {/* Chat Header */}
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      padding: "0.9rem 1.25rem",
                      borderBottom: "1px solid #f0e1cf",
                      backgroundColor: "rgba(255, 252, 247, 0.85)",
                      backdropFilter: "blur(8px)",
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                      <button
                        type="button"
                        onClick={() => setChatSidebarOpen((prev) => !prev)}
                        aria-label={chatSidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
                        style={{
                          width: "36px",
                          height: "36px",
                          borderRadius: "10px",
                          border: "1px solid #e6d8c8",
                          backgroundColor: "#ffffff",
                          color: "#2b1c11",
                          cursor: "pointer",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          fontSize: "1rem",
                        }}
                      >
                        {chatSidebarOpen ? "◧" : "☰"}
                      </button>
                      <div
                        className="genie-orb"
                        style={{
                          margin: 0,
                          width: "38px",
                          height: "38px",
                          fontSize: "1rem",
                        }}
                      >
                        T
                      </div>
                      <div>
                        <div
                          style={{
                            fontWeight: 700,
                            fontSize: "1rem",
                            color: "#2b1c11",
                            lineHeight: 1.2,
                          }}
                        >
                          Twiggy Genie
                        </div>
                        <div style={{ fontSize: "0.76rem", color: "#8a7563" }}>
                          Personal food &amp; order assistant
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Messages Feed */}
                  <div
                    style={{
                      flex: 1,
                      overflowY: "auto",
                      padding: "1.5rem 1.5rem 1rem",
                      display: "flex",
                      flexDirection: "column",
                      gap: "1rem",
                    }}
                  >
                    {chatMessages.length === 0 ? (
                      <div
                        style={{
                          margin: "auto",
                          maxWidth: "560px",
                          textAlign: "center",
                          display: "flex",
                          flexDirection: "column",
                          alignItems: "center",
                          gap: "1rem",
                        }}
                      >
                        <div
                          className="genie-orb"
                          style={{ width: "64px", height: "64px", fontSize: "1.6rem" }}
                        >
                          T
                        </div>
                        <h2 style={{ margin: 0, color: "#2b1c11", fontSize: "1.6rem" }}>
                          What are you craving today?
                        </h2>
                        <p style={{ margin: 0, color: "#6b5442", lineHeight: 1.5 }}>
                          Ask for dishes, check allergens, manage your cart, or
                          place an order in plain language.
                        </p>
                        <div
                          style={{
                            display: "flex",
                            flexWrap: "wrap",
                            justifyContent: "center",
                            gap: "0.6rem",
                            marginTop: "0.25rem",
                          }}
                        >
                          {[
                            "Find me a spicy vegetarian dinner.",
                            "Add two dosas to my cart.",
                            "What can I eat without peanuts?",
                          ].map((prompt) => (
                            <button
                              key={prompt}
                              type="button"
                              onClick={() => sendChatMessage(prompt)}
                              style={{
                                padding: "0.6rem 1rem",
                                borderRadius: "999px",
                                border: "1px solid #edd4b8",
                                background:
                                  "linear-gradient(135deg, #ffffff 0%, #fff6ec 100%)",
                                color: "#4a3322",
                                fontSize: "0.88rem",
                                cursor: "pointer",
                                boxShadow: "0 4px 12px rgba(43, 28, 17, 0.05)",
                              }}
                            >
                              “{prompt}”
                            </button>
                          ))}
                        </div>
                      </div>
                    ) : (
                      chatMessages.map((msg) => {
                        const isUser = msg.role === "user";
                        const isError = msg.role === "error";

                        if (isUser) {
                          return (
                            <div
                              key={msg.id}
                              style={{
                                alignSelf: "flex-end",
                                maxWidth: "74%",
                                padding: "0.8rem 1.05rem",
                                borderRadius: "20px 20px 6px 20px",
                                background:
                                  "linear-gradient(135deg, #f97316 0%, #ea580c 100%)",
                                color: "#ffffff",
                                boxShadow: "0 8px 20px rgba(234, 88, 12, 0.22)",
                                lineHeight: 1.5,
                                fontSize: "0.95rem",
                                whiteSpace: "pre-wrap",
                              }}
                            >
                              {msg.content}
                            </div>
                          );
                        }

                        return (
                          <div
                            key={msg.id}
                            style={{
                              alignSelf: "flex-start",
                              display: "flex",
                              alignItems: "flex-start",
                              gap: "0.65rem",
                              maxWidth: "82%",
                            }}
                          >
                            <div
                              style={{
                                width: "30px",
                                height: "30px",
                                minWidth: "30px",
                                borderRadius: "999px",
                                background:
                                  "linear-gradient(135deg, #ffedd5 0%, #fed7aa 100%)",
                                border: "1px solid #fdba74",
                                color: "#9a3412",
                                display: "flex",
                                alignItems: "center",
                                justifyContent: "center",
                                fontWeight: 700,
                                fontSize: "0.82rem",
                                marginTop: "0.15rem",
                              }}
                            >
                              T
                            </div>
                            <div
                              style={{
                                padding: "0.85rem 1.1rem",
                                borderRadius: "6px 20px 20px 20px",
                                background: isError
                                  ? "linear-gradient(135deg, #fff1f0 0%, #fde8e5 100%)"
                                  : "linear-gradient(135deg, #ffffff 0%, #fff8f0 100%)",
                                border: isError
                                  ? "1px solid #f5c2b8"
                                  : "1px solid #eedcc8",
                                borderLeft: isError
                                  ? "3px solid #dc2626"
                                  : "3px solid #f97316",
                                color: isError ? "#9a2c1d" : "#2b1c11",
                                boxShadow: "0 6px 18px rgba(43, 28, 17, 0.06)",
                                fontSize: "0.94rem",
                              }}
                            >
                              {isError ? (
                                msg.content
                              ) : (
                                <FormattedMessage content={msg.content} />
                              )}
                            </div>
                          </div>
                        );
                      })
                    )}

                    {chatBusy && (
                      <div
                        style={{
                          alignSelf: "flex-start",
                          display: "flex",
                          alignItems: "center",
                          gap: "0.65rem",
                        }}
                      >
                        <div
                          style={{
                            width: "30px",
                            height: "30px",
                            borderRadius: "999px",
                            background:
                              "linear-gradient(135deg, #ffedd5 0%, #fed7aa 100%)",
                            border: "1px solid #fdba74",
                            color: "#9a3412",
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "center",
                            fontWeight: 700,
                            fontSize: "0.82rem",
                          }}
                        >
                          T
                        </div>
                        <div
                          style={{
                            padding: "0.7rem 1rem",
                            borderRadius: "6px 18px 18px 18px",
                            backgroundColor: "#ffffff",
                            border: "1px solid #eedcc8",
                            color: "#8a7563",
                            fontSize: "0.9rem",
                          }}
                        >
                          Twiggy Genie is thinking…
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Input Dock */}
                  <div
                    style={{
                      padding: "0.95rem 1.25rem 1.1rem",
                      borderTop: "1px solid #f0e1cf",
                      backgroundColor: "rgba(255, 252, 247, 0.9)",
                    }}
                  >
                    <form
                      onSubmit={(event) => {
                        event.preventDefault();
                        sendChatMessage();
                      }}
                      style={{
                        display: "flex",
                        gap: "0.65rem",
                        alignItems: "center",
                        padding: "0.4rem 0.45rem 0.4rem 1rem",
                        borderRadius: "16px",
                        border: "1px solid #e6d3be",
                        backgroundColor: "#ffffff",
                        boxShadow: "0 6px 18px rgba(43, 28, 17, 0.05)",
                      }}
                    >
                      <input
                        value={chatInput}
                        onChange={(event) => setChatInput(event.target.value)}
                        placeholder={
                          isListening
                            ? "Listening… speak in English or Hinglish"
                            : "Ask Twiggy Genie for restaurants, dishes, allergens, or orders..."
                        }
                        disabled={chatBusy}
                        maxLength={10000}
                        style={{
                          flex: 1,
                          border: "none",
                          outline: "none",
                          background: "transparent",
                          color: "#2b1c11",
                          fontSize: "0.95rem",
                          padding: "0.45rem 0",
                        }}
                      />
                      <button
                        type="button"
                        onClick={toggleMic}
                        disabled={chatBusy}
                        aria-label={isListening ? "Stop voice input" : "Start voice input"}
                        title={isListening ? "Stop listening" : "Speak in English or Hinglish"}
                        style={{
                          width: "40px",
                          height: "40px",
                          minWidth: "40px",
                          borderRadius: "12px",
                          border: isListening
                            ? "1px solid #dc2626"
                            : "1px solid #e6d8c8",
                          backgroundColor: isListening ? "#fee2e2" : "#fffaf3",
                          color: isListening ? "#dc2626" : "#7c3f00",
                          cursor: chatBusy ? "not-allowed" : "pointer",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          fontSize: "1.05rem",
                          transition: "all 0.15s ease",
                        }}
                      >
                        {isListening ? "⏹" : "🎤"}
                      </button>
                      <button
                        type="submit"
                        className="button button-orange"
                        disabled={chatBusy || !chatInput.trim()}
                        style={{
                          whiteSpace: "nowrap",
                          padding: "0.6rem 1.15rem",
                          borderRadius: "12px",
                        }}
                      >
                        {chatBusy ? "Sending..." : "Send ↗"}
                      </button>
                    </form>
                  </div>
                </div>
              </section>
            )}
          </>
        )}

        <footer className="footer">
          <div className="footer-brand">
            <span className="footer-mark">T</span>
            twiggy genie
          </div>
          <span>Made for good food and better moods.</span>
        </footer>
      </div>
    </main>
  );
}