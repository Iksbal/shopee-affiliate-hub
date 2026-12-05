/**
 * Pilih Rapi — Shopee Affiliate Automation Bot 24/7 (Cloudflare Workers Free Tier)
 * ------------------------------------------------------------------------------
 * Fitur utama:
 * - Webhook Telegram dengan Whitelist User ID (ALLOWED_TELEGRAM_USER_ID)
 * - Teks Anti-Slop & Filter Halal mutlak via Gemini API Free Tier
 * - Visual Pinterest 2:3:
 *     Mode A: Foto produk asli dari Telegram -> disimpan ke Cloudflare R2
 *     Mode B: Visual lifestyle AI via Cloudflare Workers AI (@cf/black-forest-labs/flux-1-schnell) -> R2
 * - Approval Human-in-the-Loop via Inline Keyboard Telegram (Approve & Antrikan / Revisi / Visual AI / Tolak)
 * - Auto-Publisher 24/7 via Cloudflare Cron Triggers (08:00, 13:00, 19:00 WIB):
 *     1. Auto-post Threads (Post Utama tanpa link + Auto-Reply Link Shopee)
 *     2. Auto-update /pinterest-rss.xml (RSS 2.0 + media:content) & halaman produk /p/:id
 *     3. Kirim notifikasi terbit ke Telegram
 */

export interface Env {
  AFFILIATE_KV: KVNamespace;
  MEDIA_BUCKET: R2Bucket;
  AI: Ai;

  // Variabel non-rahasia (wrangler.toml [vars])
  BRAND_NAME: string;
  GEMINI_MODEL: string;
  PUBLIC_BASE_URL: string;
  R2_PUBLIC_URL?: string;
  PINTEREST_DOMAIN_VERIFY?: string;

  // Rahasia wajib via `npx wrangler secret put` (TIDAK PERNAH di-hardcode)
  TELEGRAM_BOT_TOKEN: string;
  ALLOWED_TELEGRAM_USER_ID: string;
  GEMINI_API_KEY: string;
  THREADS_ACCESS_TOKEN: string;
  THREADS_USER_ID?: string;
  TELEGRAM_WEBHOOK_SECRET?: string;
}

interface AffiliateItem {
  id: string;
  status: "DRAFT" | "APPROVED" | "PUBLISHED";
  createdAt: string;
  approvedAt?: string;
  publishedAt?: string;
  shopeeLink: string;
  productHint: string;
  namaProduk: string;
  kategori: string;
  kisaranHarga: string;
  pinterestBoard: string;
  temaWarna: string;
  threadsPostUtama: string;
  threadsReplyLink: string;
  pinterestJudulSeo: string;
  pinterestDeskripsiSeo: string;
  fluxPrompt: string;
  imageMode: "ORIGINAL_PHOTO" | "WORKERS_AI_FLUX";
  r2Key: string;
  imageContentType: string;
  imageSize: number;
  threadsMainPostId?: string;
  threadsReplyPostId?: string;
  revisionCount: number;
}

interface GeminiDraftResult {
  halal_ok: boolean;
  alasan_penolakan?: string;
  nama_produk: string;
  kategori: string;
  kisaran_harga: string;
  pinterest_board: string;
  tema_warna: string;
  threads_post_utama: string;
  threads_reply_link: string;
  pinterest_judul_seo: string;
  pinterest_deskripsi_seo: string;
  flux_prompt: string;
}

interface TelegramUpdate {
  update_id: number;
  message?: TelegramMessage;
  callback_query?: TelegramCallbackQuery;
}

interface TelegramMessage {
  message_id: number;
  from?: { id: number; first_name?: string; username?: string };
  chat: { id: number; type: string };
  text?: string;
  caption?: string;
  photo?: Array<{ file_id: string; width: number; height: number; file_size?: number }>;
}

interface TelegramCallbackQuery {
  id: string;
  from: { id: number; first_name?: string };
  message?: TelegramMessage;
  data?: string;
}

const KV_KEYS = {
  APPROVED_QUEUE: "APPROVED_QUEUE",
  PUBLISHED_ITEMS: "PUBLISHED_ITEMS",
  DRAFT_PREFIX: "DRAFT:",
};

const SHOPEE_URL_REGEX = /https?:\/\/(?:s\.)?shopee\.co\.id\/\S+/i;
const URL_IN_TEXT_REGEX = /https?:\/\/\S+|s\.shopee\.co\.id\/\S+|shopee\.co\.id\/\S+/gi;

const BANNED_SLOP_PHRASES = [
  "game-changer",
  "game changer",
  "revolusioner",
  "transformative",
  "elevate",
  "unlock",
  "delve",
  "seamless",
  "cutting-edge",
  "di era digital",
  "tak bisa dipungkiri",
  "tidak bisa dipungkiri",
  "bukan sekadar",
  "mari kita selami",
  "tanpa basa-basi",
  "kesimpulannya",
  "dijamin 100%",
  "paling laris nomor 1",
];

const GEMINI_SYSTEM_PROMPT = `Kamu adalah kurator produk Shopee Indonesia untuk brand "Pilih Rapi".
Patuhi seluruh aturan berikut secara ketat:
1. FILTER HALAL & THOYIB MUTLAK: Hanya setujui produk yang 100% halal, jujur, dan bermanfaat (buku original, alat kerja/desk setup, gadget produktivitas, organizer/dekorasi kamar minimalis, perlengkapan ibadah muslim, pakaian/tas harian sopan). Jika produk terindikasi haram, syubhat, bajakan, membuka aurat, atau klaim medis bohong, set "halal_ok": false dan jelaskan alasannya.
2. ANTI-SLOP (stop-slop + no-ai-slop + antislop-copywriting):
   - Tulis bahasa Indonesia natural seperti manusia bercerita santai.
   - DILARANG memakai em-dash (—) dan double-dash (--).
   - DILARANG memakai emoji dekoratif.
   - DILARANG memakai frasa klise AI: game-changer, revolusioner, elevate, unlock, seamless, di era digital, tak bisa dipungkiri, bukan sekadar X melainkan Y, mari kita selami, tanpa basa-basi, kesimpulannya.
   - DILARANG mengarang angka terjual, rating, atau testimoni palsu.
3. THREADS POST UTAMA: Maksimal 430 karakter, 2 sampai 3 paragraf pendek, fokus pada masalah harian yang relate dan solusi nyata, akhiri dengan 1 pertanyaan santai. DILARANG KERAS mencantumkan URL/link apa pun.
4. THREADS REPLY LINK: 1 kalimat pendek, sopan, natural, dan wajib memuat placeholder persis {link}.
5. PINTEREST SEO:
   - pinterest_judul_seo: maksimal 95 karakter, jelas, mengandung kata kunci pencarian bahasa Indonesia.
   - pinterest_deskripsi_seo: maksimal 420 karakter, informatif, akhiri dengan 3 sampai 4 hashtag relevan.
6. FLUX PROMPT: Tulis prompt bahasa Inggris untuk fotografi produk lifestyle editorial rasio vertikal 2:3, pencahayaan jendela alami hangat, meja kayu oak muda atau kamar minimalis warna krem linen (#F6F1E7), tanpa teks, tanpa watermark, tanpa logo, tanpa orang.
7. Kembalikan HANYA JSON valid tanpa markdown code fence.`;

// ==============================================================================
// UTILITY & SANITIZER
// ==============================================================================

function getBaseUrl(env: Env, requestUrl?: string): string {
  const configured = (env.PUBLIC_BASE_URL || "").trim().replace(/\/+$/, "");
  if (configured && !configured.includes("SUBDOMAIN-ANDA")) {
    return configured;
  }
  if (requestUrl) {
    return new URL(requestUrl).origin;
  }
  return configured;
}

function getPublicMediaUrl(env: Env, r2Key: string, requestUrl?: string): string {
  const r2Base = (env.R2_PUBLIC_URL || "").trim().replace(/\/+$/, "");
  if (r2Base) {
    return `${r2Base}/${r2Key}`;
  }
  return `${getBaseUrl(env, requestUrl)}/media/${r2Key}`;
}

function isUserAllowed(env: Env, userId?: number): boolean {
  if (!userId) return false;
  const allowedList = (env.ALLOWED_TELEGRAM_USER_ID || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  return allowedList.includes(String(userId));
}

function sanitizeAntiSlop(input: string, stripUrls = false): string {
  let out = (input || "")
    .replace(/—/g, ", ")
    .replace(/--/g, "-")
    .replace(/[\u{1F300}-\u{1F9FF}\u{2600}-\u{27BF}]/gu, "")
    .trim();

  if (stripUrls) {
    out = out.replace(URL_IN_TEXT_REGEX, "").trim();
  }

  for (const phrase of BANNED_SLOP_PHRASES) {
    const rx = new RegExp(phrase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi");
    out = out.replace(rx, "");
  }

  return out
    .replace(/[ \t]{2,}/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function escapeXml(str: string): string {
  return (str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

function escapeHtml(str: string): string {
  return (str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function generateItemId(): string {
  const now = new Date();
  const y = String(now.getUTCFullYear()).slice(-2);
  const m = String(now.getUTCMonth() + 1).padStart(2, "0");
  const d = String(now.getUTCDate()).padStart(2, "0");
  const rand = Math.random().toString(36).slice(2, 6).toUpperCase();
  return `AFF-${y}${m}${d}-${rand}`;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function base64ToUint8Array(base64: string): Uint8Array {
  const clean = base64.replace(/^data:image\/\w+;base64,/, "");
  const binary = atob(clean);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

// ==============================================================================
// KV STORAGE HELPERS
// ==============================================================================

async function getQueue(env: Env): Promise<AffiliateItem[]> {
  const raw = await env.AFFILIATE_KV.get(KV_KEYS.APPROVED_QUEUE);
  if (!raw) return [];
  try {
    return JSON.parse(raw) as AffiliateItem[];
  } catch {
    return [];
  }
}

async function saveQueue(env: Env, queue: AffiliateItem[]): Promise<void> {
  await env.AFFILIATE_KV.put(KV_KEYS.APPROVED_QUEUE, JSON.stringify(queue));
}

async function getPublishedItems(env: Env): Promise<AffiliateItem[]> {
  const raw = await env.AFFILIATE_KV.get(KV_KEYS.PUBLISHED_ITEMS);
  if (!raw) return [];
  try {
    return JSON.parse(raw) as AffiliateItem[];
  } catch {
    return [];
  }
}

async function savePublishedItems(env: Env, items: AffiliateItem[]): Promise<void> {
  // Simpan 50 item terbaru untuk feed RSS & halaman produk
  await env.AFFILIATE_KV.put(KV_KEYS.PUBLISHED_ITEMS, JSON.stringify(items.slice(0, 50)));
}

async function saveDraft(env: Env, item: AffiliateItem): Promise<void> {
  await env.AFFILIATE_KV.put(`${KV_KEYS.DRAFT_PREFIX}${item.id}`, JSON.stringify(item), {
    expirationTtl: 60 * 60 * 24 * 7, // Draft disimpan 7 hari
  });
}

async function getDraft(env: Env, id: string): Promise<AffiliateItem | null> {
  const raw = await env.AFFILIATE_KV.get(`${KV_KEYS.DRAFT_PREFIX}${id}`);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AffiliateItem;
  } catch {
    return null;
  }
}

async function deleteDraft(env: Env, id: string): Promise<void> {
  await env.AFFILIATE_KV.delete(`${KV_KEYS.DRAFT_PREFIX}${id}`);
}

// ==============================================================================
// TELEGRAM API HELPERS
// ==============================================================================

async function telegramCall(
  env: Env,
  method: string,
  payload: Record<string, unknown>
): Promise<Record<string, unknown>> {
  const res = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = (await res.json()) as Record<string, unknown>;
  if (!res.ok || data.ok === false) {
    throw new Error(`Telegram ${method} gagal: ${JSON.stringify(data)}`);
  }
  return data;
}

async function sendTelegramText(
  env: Env,
  chatId: number | string,
  text: string,
  replyMarkup?: Record<string, unknown>
): Promise<void> {
  await telegramCall(env, "sendMessage", {
    chat_id: chatId,
    text,
    disable_web_page_preview: true,
    ...(replyMarkup ? { reply_markup: replyMarkup } : {}),
  });
}

async function sendTelegramPhoto(
  env: Env,
  chatId: number | string,
  photoUrl: string,
  caption: string,
  replyMarkup?: Record<string, unknown>
): Promise<void> {
  await telegramCall(env, "sendPhoto", {
    chat_id: chatId,
    photo: photoUrl,
    caption: caption.slice(0, 1024),
    ...(replyMarkup ? { reply_markup: replyMarkup } : {}),
  });
}

async function downloadTelegramFileToR2(
  env: Env,
  fileId: string,
  r2Key: string
): Promise<{ contentType: string; size: number }> {
  const info = await telegramCall(env, "getFile", { file_id: fileId });
  const result = info.result as { file_path?: string } | undefined;
  if (!result?.file_path) {
    throw new Error("File path foto Telegram tidak ditemukan.");
  }

  const fileRes = await fetch(
    `https://api.telegram.org/file/bot${env.TELEGRAM_BOT_TOKEN}/${result.file_path}`
  );
  if (!fileRes.ok) {
    throw new Error(`Gagal mengunduh foto dari Telegram (HTTP ${fileRes.status}).`);
  }

  const buffer = await fileRes.arrayBuffer();
  const contentType = fileRes.headers.get("content-type") || "image/jpeg";
  await env.MEDIA_BUCKET.put(r2Key, buffer, {
    httpMetadata: { contentType },
  });

  return { contentType, size: buffer.byteLength };
}

// ==============================================================================
// GEMINI API (FREE TIER) — COPYWRITING ANTI-SLOP & HALAL FILTER
// ==============================================================================

async function generateCopyWithGemini(
  env: Env,
  shopeeLink: string,
  productHint: string,
  revisionNote = ""
): Promise<GeminiDraftResult> {
  const model = (env.GEMINI_MODEL || "gemini-3.5-flash-lite").trim();
  const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent?key=${encodeURIComponent(env.GEMINI_API_KEY)}`;

  const prompt = [
    `Info produk dari pemilik akun:`,
    `- Link Shopee Affiliate: ${shopeeLink}`,
    `- Nama / Harga / Keterangan: ${productHint}`,
    revisionNote ? `- Catatan revisi: ${revisionNote}` : "",
    ``,
    `Kembalikan JSON dengan struktur persis berikut:`,
    `{`,
    `  "halal_ok": true,`,
    `  "alasan_penolakan": "",`,
    `  "nama_produk": "Nama produk singkat maks 60 karakter",`,
    `  "kategori": "Contoh: Desk Setup & Produktivitas / Home Decor & Kamar Estetik / Perlengkapan Ibadah",`,
    `  "kisaran_harga": "Contoh: Rp 45.000 - Rp 95.000",`,
    `  "pinterest_board": "Pilih satu: Inspirasi Kamar Kos | Desk Setup Minimalis | Rekomendasi Buku | Perlengkapan Ibadah | Outfit & Harian",`,
    `  "tema_warna": "Pilih satu: warm_paper | sage_editorial | espresso_linen | terracotta_sand | slate_ivory",`,
    `  "threads_post_utama": "Cerita 2-3 paragraf singkat tanpa link dan tanpa emoji",`,
    `  "threads_reply_link": "1 kalimat sopan mengandung {link}",`,
    `  "pinterest_judul_seo": "Judul SEO maks 95 karakter",`,
    `  "pinterest_deskripsi_seo": "Deskripsi SEO maks 420 karakter diakhiri 3-4 hashtag",`,
    `  "flux_prompt": "Detailed English editorial lifestyle photography prompt in 2:3 vertical composition, natural warm window light, minimal aesthetic, no text, no watermark"`,
    `}`,
  ]
    .filter(Boolean)
    .join("\n");

  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      system_instruction: { parts: [{ text: GEMINI_SYSTEM_PROMPT }] },
      contents: [{ parts: [{ text: prompt }] }],
      generationConfig: {
        temperature: revisionNote ? 0.75 : 0.5,
        responseMimeType: "application/json",
      },
    }),
  });

  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Gemini API HTTP ${res.status}: ${errText.slice(0, 300)}`);
  }

  const body = (await res.json()) as {
    candidates?: Array<{ content?: { parts?: Array<{ text?: string }> } }>;
  };
  const rawText = body.candidates?.[0]?.content?.parts?.[0]?.text || "";
  const cleaned = rawText.replace(/^```(?:json)?\s*|\s*```$/g, "").trim();
  return JSON.parse(cleaned) as GeminiDraftResult;
}

// ==============================================================================
// CLOUDFLARE WORKERS AI (FLUX-1-SCHNELL) — MODE B VISUAL LIFESTYLE 2:3
// ==============================================================================

async function generateFluxImageToR2(
  env: Env,
  prompt: string,
  r2Key: string
): Promise<{ contentType: string; size: number }> {
  const safePrompt = `${prompt}, editorial photography, vertical 2:3 portrait framing, warm natural morning sunlight, clean cozy minimal Indonesian home aesthetic, crisp focus, no text, no letters, no watermark, no logos`;

  const result = (await env.AI.run("@cf/black-forest-labs/flux-1-schnell" as keyof AiModels, {
    prompt: safePrompt,
    steps: 4,
    width: 768,
    height: 1152,
  } as never)) as { image?: string } | ReadableStream | ArrayBuffer | Uint8Array;

  let bytes: Uint8Array;
  let contentType = "image/jpeg";

  if (result && typeof result === "object" && "image" in result && typeof result.image === "string") {
    bytes = base64ToUint8Array(result.image);
    contentType = "image/jpeg";
  } else if (result instanceof Uint8Array) {
    bytes = result;
    contentType = "image/png";
  } else if (result instanceof ArrayBuffer) {
    bytes = new Uint8Array(result);
    contentType = "image/png";
  } else {
    const buf = await new Response(result as BodyInit).arrayBuffer();
    bytes = new Uint8Array(buf);
    contentType = "image/png";
  }

  await env.MEDIA_BUCKET.put(r2Key, bytes, {
    httpMetadata: { contentType },
  });

  return { contentType, size: bytes.byteLength };
}

// ==============================================================================
// THREADS OFFICIAL GRAPH API — POST UTAMA + AUTO-REPLY LINK SHOPEE
// ==============================================================================

async function publishThreadsText(
  env: Env,
  text: string,
  replyToId?: string
): Promise<string> {
  const userId = (env.THREADS_USER_ID || "me").trim() || "me";
  const createParams = new URLSearchParams({
    media_type: "TEXT",
    text,
    access_token: env.THREADS_ACCESS_TOKEN,
  });
  if (replyToId) {
    createParams.set("reply_to_id", replyToId);
  }

  const createRes = await fetch(`https://graph.threads.net/v1.0/${encodeURIComponent(userId)}/threads`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: createParams.toString(),
  });
  const createData = (await createRes.json()) as { id?: string; error?: unknown };
  if (!createRes.ok || !createData.id) {
    throw new Error(`Threads create gagal: ${JSON.stringify(createData)}`);
  }

  await sleep(3000);

  const pubParams = new URLSearchParams({
    creation_id: createData.id,
    access_token: env.THREADS_ACCESS_TOKEN,
  });
  const pubRes = await fetch(
    `https://graph.threads.net/v1.0/${encodeURIComponent(userId)}/threads_publish`,
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: pubParams.toString(),
    }
  );
  const pubData = (await pubRes.json()) as { id?: string; error?: unknown };
  if (!pubRes.ok || !pubData.id) {
    throw new Error(`Threads publish gagal: ${JSON.stringify(pubData)}`);
  }
  return pubData.id;
}

async function publishNextApprovedItem(
  env: Env,
  triggerSource: string,
  requestUrl?: string
): Promise<{ published: boolean; item?: AffiliateItem; message: string }> {
  const queue = await getQueue(env);
  if (queue.length === 0) {
    return { published: false, message: "APPROVED_QUEUE kosong." };
  }

  const item = queue.shift()!;
  const replyText = item.threadsReplyLink.replace("{link}", item.shopeeLink);

  // Guard akhir: pastikan Post Utama bebas URL
  if (URL_IN_TEXT_REGEX.test(item.threadsPostUtama)) {
    throw new Error(`Dibatalkan: Post Utama ${item.id} terdeteksi mengandung URL.`);
  }

  // 1. Terbitkan Post Utama Threads (tanpa link)
  const mainPostId = await publishThreadsText(env, item.threadsPostUtama);

  // 2. Jeda 15 detik lalu kirim Reply Komentar Pertama berisi Link Shopee
  await sleep(15000);
  const replyPostId = await publishThreadsText(env, replyText, mainPostId);

  // 3. Simpan perubahan antrean & tambahkan ke daftar PUBLISHED_ITEMS (otomatis masuk /pinterest-rss.xml)
  item.status = "PUBLISHED";
  item.publishedAt = new Date().toISOString();
  item.threadsMainPostId = mainPostId;
  item.threadsReplyPostId = replyPostId;

  await saveQueue(env, queue);
  const publishedList = await getPublishedItems(env);
  publishedList.unshift(item);
  await savePublishedItems(env, publishedList);

  const baseUrl = getBaseUrl(env, requestUrl);
  const pageUrl = `${baseUrl}/p/${item.id.toLowerCase()}`;
  const rssUrl = `${baseUrl}/pinterest-rss.xml`;

  // 4. Kirim notifikasi PUBLISHED ke Telegram pemilik
  const ownerChatId = env.ALLOWED_TELEGRAM_USER_ID.split(",")[0].trim();
  const notif = [
    `PUBLISHED (${item.id})`,
    `Pemicu: ${triggerSource}`,
    `Produk: ${item.namaProduk}`,
    `Threads Post ID: ${mainPostId}`,
    `Threads Reply ID: ${replyPostId}`,
    `Halaman Produk & Pinterest RSS: ${pageUrl}`,
    `Feed RSS Aktif: ${rssUrl}`,
    `Sisa antrean APPROVED_QUEUE: ${queue.length} produk`,
  ].join("\n");
  await sendTelegramText(env, ownerChatId, notif);

  return { published: true, item, message: notif };
}

// ==============================================================================
// PREVIEW APPROVAL KE TELEGRAM
// ==============================================================================

async function sendDraftPreview(
  env: Env,
  chatId: number | string,
  item: AffiliateItem,
  requestUrl?: string
): Promise<void> {
  const mediaUrl = getPublicMediaUrl(env, item.r2Key, requestUrl);
  const replyResolved = item.threadsReplyLink.replace("{link}", item.shopeeLink);
  const modeLabel = item.imageMode === "ORIGINAL_PHOTO" ? "Mode A (Foto Produk Asli)" : "Mode B (Workers AI Flux 2:3)";

  const keyboard = {
    inline_keyboard: [
      [
        { text: "✅ APPROVE & ANTRIKAN", callback_data: `approve:${item.id}` },
        { text: "🔄 REVISI", callback_data: `revise:${item.id}` },
      ],
      [
        { text: "🎨 VISUAL AI FLUX", callback_data: `flux:${item.id}` },
        { text: "✖️ TOLAK", callback_data: `reject:${item.id}` },
      ],
    ],
  };

  const photoCaption = [
    `PREVIEW DRAFT ${item.id} (Revisi #${item.revisionCount})`,
    `Produk: ${item.namaProduk}`,
    `Harga: ${item.kisaranHarga} | Board: ${item.pinterestBoard}`,
    `Visual: ${modeLabel}`,
    ``,
    `Pinterest SEO:`,
    `${item.pinterestJudulSeo}`,
  ].join("\n");

  try {
    await sendTelegramPhoto(env, chatId, mediaUrl, photoCaption);
  } catch (err) {
    await sendTelegramText(
      env,
      chatId,
      `${photoCaption}\n\n(Preview gambar tersimpan di: ${mediaUrl})\nCatatan: ${String(err)}`
    );
  }

  const copyDetails = [
    `DRAF THREADS POST UTAMA (Tanpa Link):`,
    item.threadsPostUtama,
    ``,
    `DRAF REPLY KOMENTAR 1 (Link Shopee):`,
    replyResolved,
    ``,
    `DESKRIPSI PINTEREST SEO:`,
    item.pinterestDeskripsiSeo,
    ``,
    `Pilih tindakan di tombol bawah:`,
  ].join("\n");

  await sendTelegramText(env, chatId, copyDetails, keyboard);
}

// ==============================================================================
// TELEGRAM MESSAGE & CALLBACK HANDLERS
// ==============================================================================

async function handleTelegramMessage(
  env: Env,
  msg: TelegramMessage,
  requestUrl: string
): Promise<void> {
  const chatId = msg.chat.id;
  const text = (msg.text || msg.caption || "").trim();

  if (text.startsWith("/start") || text.startsWith("/help")) {
    const baseUrl = getBaseUrl(env, requestUrl);
    await sendTelegramText(
      env,
      chatId,
      [
        `Bot ${env.BRAND_NAME || "Pilih Rapi"} 24/7 aktif di Cloudflare Workers.`,
        ``,
        `Cara pakai:`,
        `1. Kirim FOTO PRODUK + caption berisi link Shopee (https://s.shopee.co.id/...) + nama & harga.`,
        `   Tambahkan kata #flux jika ingin langsung generate visual AI 2:3.`,
        `2. Cek preview gambar & draf teks, lalu tekan tombol APPROVE & ANTRIKAN atau REVISI.`,
        `3. Jadwal auto-publish otomatis: 08:00, 13:00, dan 19:00 WIB.`,
        ``,
        `Perintah cepat:`,
        `/status - Cek ringkasan antrean & RSS`,
        `/queue - Daftar produk di APPROVED_QUEUE`,
        `/publish_now - Terbitkan 1 item teratas sekarang`,
        ``,
        `RSS Pinterest: ${baseUrl}/pinterest-rss.xml`,
      ].join("\n")
    );
    return;
  }

  if (text.startsWith("/status") || text.startsWith("/queue")) {
    const queue = await getQueue(env);
    const published = await getPublishedItems(env);
    const baseUrl = getBaseUrl(env, requestUrl);
    const queueLines =
      queue.length > 0
        ? queue.map((q, i) => `${i + 1}. ${q.id} - ${q.namaProduk} (${q.pinterestBoard})`).join("\n")
        : "Kosong. Kirim foto produk + link Shopee untuk menambah antrean.";

    await sendTelegramText(
      env,
      chatId,
      [
        `Status ${env.BRAND_NAME || "Pilih Rapi"}:`,
        `- APPROVED_QUEUE: ${queue.length} produk`,
        `- PUBLISHED (RSS aktif): ${published.length} produk`,
        ``,
        `Antrean terbit berikutnya:`,
        queueLines,
        ``,
        `Status Page: ${baseUrl}/`,
        `RSS Pinterest: ${baseUrl}/pinterest-rss.xml`,
      ].join("\n")
    );
    return;
  }

  if (text.startsWith("/publish_now")) {
    await sendTelegramText(env, chatId, "Memproses publikasi 1 item teratas dari APPROVED_QUEUE...");
    const result = await publishNextApprovedItem(env, "Manual /publish_now", requestUrl);
    if (!result.published) {
      await sendTelegramText(env, chatId, result.message);
    }
    return;
  }

  const urlMatch = text.match(SHOPEE_URL_REGEX);
  if (!urlMatch) {
    await sendTelegramText(
      env,
      chatId,
      "Kirim foto produk dengan caption berisi link Shopee (https://s.shopee.co.id/...) + nama & harga produk, atau ketik /status."
    );
    return;
  }

  const shopeeLink = urlMatch[0].replace(/[.,)]+$/, "");
  const wantFluxDirect = /#flux|\bmode:flux\b/i.test(text);
  const productHint = text
    .replace(SHOPEE_URL_REGEX, "")
    .replace(/#flux|\bmode:flux\b/gi, "")
    .trim();

  if (!productHint) {
    await sendTelegramText(
      env,
      chatId,
      "Tambahkan nama produk & kisaran harga di sebelah link Shopee supaya Gemini AI menulis deskripsi yang akurat.\nContoh: https://s.shopee.co.id/xxxx Lampu Meja Lipit Warm Rp 65rb"
    );
    return;
  }

  const hasPhoto = Array.isArray(msg.photo) && msg.photo.length > 0;
  await sendTelegramText(
    env,
    chatId,
    `Diterima. Gemini AI sedang mengecek filter Halal dan menyusun draf Threads + Pinterest untuk "${productHint.slice(0, 60)}"...`
  );

  const aiDraft = await generateCopyWithGemini(env, shopeeLink, productHint);
  if (!aiDraft.halal_ok) {
    await sendTelegramText(
      env,
      chatId,
      `DITOLAK FILTER HALAL & THOYIB:\n${aiDraft.alasan_penolakan || "Produk tidak memenuhi kriteria kurasi halal."}`
    );
    return;
  }

  const id = generateItemId();
  let r2Key = "";
  let imageMeta = { contentType: "image/jpeg", size: 0 };
  let imageMode: "ORIGINAL_PHOTO" | "WORKERS_AI_FLUX" = "ORIGINAL_PHOTO";

  if (hasPhoto && !wantFluxDirect) {
    const largestPhoto = msg.photo![msg.photo!.length - 1];
    r2Key = `products/${id}_orig.jpg`;
    imageMeta = await downloadTelegramFileToR2(env, largestPhoto.file_id, r2Key);
    imageMode = "ORIGINAL_PHOTO";
  } else {
    r2Key = `products/${id}_flux.jpg`;
    imageMeta = await generateFluxImageToR2(env, aiDraft.flux_prompt || aiDraft.nama_produk, r2Key);
    imageMode = "WORKERS_AI_FLUX";
  }

  const postUtamaClean = sanitizeAntiSlop(aiDraft.threads_post_utama, true);
  let replyClean = sanitizeAntiSlop(aiDraft.threads_reply_link, false);
  if (!replyClean.includes("{link}")) {
    replyClean = `${replyClean} {link}`.trim();
  }

  const item: AffiliateItem = {
    id,
    status: "DRAFT",
    createdAt: new Date().toISOString(),
    shopeeLink,
    productHint,
    namaProduk: sanitizeAntiSlop(aiDraft.nama_produk, true).slice(0, 80),
    kategori: sanitizeAntiSlop(aiDraft.kategori, true) || "Home Decor & Produktivitas",
    kisaranHarga: sanitizeAntiSlop(aiDraft.kisaran_harga, true) || "Cek di Shopee",
    pinterestBoard: sanitizeAntiSlop(aiDraft.pinterest_board, true) || "Inspirasi Kamar Kos",
    temaWarna: aiDraft.tema_warna || "warm_paper",
    threadsPostUtama: postUtamaClean,
    threadsReplyLink: replyClean,
    pinterestJudulSeo: sanitizeAntiSlop(aiDraft.pinterest_judul_seo, true).slice(0, 100),
    pinterestDeskripsiSeo: sanitizeAntiSlop(aiDraft.pinterest_deskripsi_seo, true).slice(0, 480),
    fluxPrompt: aiDraft.flux_prompt || `${aiDraft.nama_produk} on minimal oak wood desk`,
    imageMode,
    r2Key,
    imageContentType: imageMeta.contentType,
    imageSize: imageMeta.size,
    revisionCount: 0,
  };

  await saveDraft(env, item);
  await sendDraftPreview(env, chatId, item, requestUrl);
}

async function handleCallbackQuery(
  env: Env,
  cb: TelegramCallbackQuery,
  requestUrl: string
): Promise<void> {
  const chatId = cb.message?.chat.id || cb.from.id;
  const data = cb.data || "";
  const [action, id] = data.split(":");

  await telegramCall(env, "answerCallbackQuery", {
    callback_query_id: cb.id,
    text: action === "approve" ? "Memasukkan ke antrean..." : "Memproses permintaan...",
  });

  if (!id) return;
  const draft = await getDraft(env, id);
  if (!draft) {
    await sendTelegramText(env, chatId, `Draft ${id} sudah tidak ditemukan (mungkin sudah di-approve atau dihapus).`);
    return;
  }

  if (action === "approve") {
    draft.status = "APPROVED";
    draft.approvedAt = new Date().toISOString();
    const queue = await getQueue(env);
    queue.push(draft);
    await saveQueue(env, queue);
    await deleteDraft(env, id);

    await sendTelegramText(
      env,
      chatId,
      [
        `APPROVED: ${draft.id} (${draft.namaProduk})`,
        `Posisi antrean: #${queue.length} di APPROVED_QUEUE.`,
        `Akan diterbitkan otomatis pada jadwal berikutnya (08:00 / 13:00 / 19:00 WIB), atau ketik /publish_now untuk langsung tayang sekarang.`,
      ].join("\n")
    );
    return;
  }

  if (action === "reject") {
    await deleteDraft(env, id);
    await sendTelegramText(env, chatId, `Draft ${id} dibatalkan dan dihapus.`);
    return;
  }

  if (action === "revise") {
    await sendTelegramText(env, chatId, `Menyusun ulang naskah ${id} dengan sudut pandang berbeda...`);
    const revised = await generateCopyWithGemini(
      env,
      draft.shopeeLink,
      draft.productHint,
      `Ini revisi ke-${draft.revisionCount + 1}. Gunakan hook cerita dan pertanyaan penutup yang berbeda dari sebelumnya: "${draft.threadsPostUtama.slice(0, 120)}".`
    );
    if (!revised.halal_ok) {
      await sendTelegramText(env, chatId, `Revisi ditolak Filter Halal: ${revised.alasan_penolakan || ""}`);
      return;
    }

    draft.threadsPostUtama = sanitizeAntiSlop(revised.threads_post_utama, true);
    let replyClean = sanitizeAntiSlop(revised.threads_reply_link, false);
    if (!replyClean.includes("{link}")) replyClean = `${replyClean} {link}`.trim();
    draft.threadsReplyLink = replyClean;
    draft.pinterestJudulSeo = sanitizeAntiSlop(revised.pinterest_judul_seo, true).slice(0, 100);
    draft.pinterestDeskripsiSeo = sanitizeAntiSlop(revised.pinterest_deskripsi_seo, true).slice(0, 480);
    draft.fluxPrompt = revised.flux_prompt || draft.fluxPrompt;
    draft.revisionCount += 1;

    await saveDraft(env, draft);
    await sendDraftPreview(env, chatId, draft, requestUrl);
    return;
  }

  if (action === "flux") {
    await sendTelegramText(env, chatId, `Membuat visual lifestyle 2:3 via Cloudflare Workers AI Flux untuk ${id}...`);
    const fluxKey = `products/${draft.id}_flux_v${draft.revisionCount + 1}.jpg`;
    const meta = await generateFluxImageToR2(env, draft.fluxPrompt || draft.namaProduk, fluxKey);
    draft.r2Key = fluxKey;
    draft.imageContentType = meta.contentType;
    draft.imageSize = meta.size;
    draft.imageMode = "WORKERS_AI_FLUX";
    draft.revisionCount += 1;

    await saveDraft(env, draft);
    await sendDraftPreview(env, chatId, draft, requestUrl);
  }
}

// ==============================================================================
// PUBLIC ENDPOINTS: PINTEREST RSS 2.0, PRODUCT PAGE, MEDIA R2, STATUS PAGE
// ==============================================================================

async function renderPinterestRss(env: Env, requestUrl: string): Promise<Response> {
  const items = await getPublishedItems(env);
  const baseUrl = getBaseUrl(env, requestUrl);
  const brand = env.BRAND_NAME || "Pilih Rapi";
  const nowRfc = new Date().toUTCString();
  const useDirectShopee = new URL(requestUrl).searchParams.get("direct") === "1";

  const itemXml = items
    .map((item) => {
      const mediaUrl = getPublicMediaUrl(env, item.r2Key, requestUrl);
      const linkUrl = useDirectShopee ? item.shopeeLink : `${baseUrl}/p/${item.id.toLowerCase()}`;
      const pubDate = new Date(item.publishedAt || item.createdAt).toUTCString();
      const descHtml = `<p><img src="${escapeXml(mediaUrl)}" alt="${escapeXml(item.pinterestJudulSeo)}" /></p><p>${escapeXml(item.pinterestDeskripsiSeo)}</p>`;

      return [
        `    <item>`,
        `      <title>${escapeXml(item.pinterestJudulSeo)}</title>`,
        `      <link>${escapeXml(linkUrl)}</link>`,
        `      <guid isPermaLink="false">pilih-rapi-${escapeXml(item.id.toLowerCase())}</guid>`,
        `      <pubDate>${escapeXml(pubDate)}</pubDate>`,
        `      <description>${escapeXml(descHtml)}</description>`,
        `      <enclosure url="${escapeXml(mediaUrl)}" type="${escapeXml(item.imageContentType || "image/jpeg")}" length="${item.imageSize || 0}" />`,
        `      <media:content url="${escapeXml(mediaUrl)}" medium="image" type="${escapeXml(item.imageContentType || "image/jpeg")}" />`,
        `      <category>${escapeXml(item.pinterestBoard)}</category>`,
        `    </item>`,
      ].join("\n");
    })
    .join("\n");

  const xml = [
    `<?xml version="1.0" encoding="UTF-8"?>`,
    `<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/" xmlns:atom="http://www.w3.org/2005/Atom">`,
    `  <channel>`,
    `    <title>${escapeXml(brand)} - Kurasi Produk Halal &amp; Minimalis</title>`,
    `    <link>${escapeXml(baseUrl)}</link>`,
    `    <description>Rekomendasi produk halal, rapi, dan fungsional untuk meja kerja, kamar kos, buku original, dan perlengkapan ibadah.</description>`,
    `    <language>id-ID</language>`,
    `    <lastBuildDate>${escapeXml(nowRfc)}</lastBuildDate>`,
    `    <atom:link href="${escapeXml(baseUrl)}/pinterest-rss.xml" rel="self" type="application/rss+xml" />`,
    itemXml,
    `  </channel>`,
    `</rss>`,
  ].join("\n");

  return new Response(xml, {
    headers: {
      "Content-Type": "application/rss+xml; charset=utf-8",
      "Cache-Control": "public, max-age=300",
    },
  });
}

async function renderProductPage(env: Env, itemId: string, requestUrl: string): Promise<Response> {
  const published = await getPublishedItems(env);
  const queue = await getQueue(env);
  const target = [...published, ...queue].find(
    (x) => x.id.toLowerCase() === itemId.toLowerCase()
  );

  if (!target) {
    return new Response("Produk tidak ditemukan.", { status: 404 });
  }

  const mediaUrl = getPublicMediaUrl(env, target.r2Key, requestUrl);
  const verifyMeta = env.PINTEREST_DOMAIN_VERIFY
    ? `<meta name="p:domain_verify" content="${escapeHtml(env.PINTEREST_DOMAIN_VERIFY)}"/>`
    : "";

  const html = `<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  ${verifyMeta}
  <title>${escapeHtml(target.pinterestJudulSeo)}</title>
  <meta property="og:title" content="${escapeHtml(target.pinterestJudulSeo)}">
  <meta property="og:description" content="${escapeHtml(target.pinterestDeskripsiSeo)}">
  <meta property="og:image" content="${escapeHtml(mediaUrl)}">
  <style>
    :root {
      --bg: #F6F1E7;
      --surface: #FFFFFF;
      --ink: #1F1D1A;
      --muted: #5E584F;
      --accent: #8C4A27;
      --accent-ink: #FFFFFF;
      --rule: #D5C9B6;
      --font-serif: Georgia, serif;
      --font-sans: system-ui, -apple-system, sans-serif;
    }
    *, *::before, *::after { box-sizing: border-box; }
    html, body { margin: 0; background: var(--bg); color: var(--ink); font-family: var(--font-sans); line-height: 1.55; overflow-x: clip; }
    .wrap { max-width: 780px; margin: 0 auto; padding: 28px 18px 56px; }
    .card { display: grid; grid-template-columns: 260px minmax(0, 1fr); gap: 24px; background: var(--surface); border: 1px solid var(--rule); border-radius: 10px; padding: 22px; align-items: start; }
    .card img { width: 100%; height: auto; aspect-ratio: 2 / 3; object-fit: cover; border-radius: 6px; border: 1px solid var(--rule); display: block; }
    .cat { font-size: 14px; font-weight: 700; color: var(--accent); margin-bottom: 8px; }
    h1 { font-family: var(--font-serif); font-size: 26px; line-height: 1.25; margin: 0 0 12px; }
    .desc { color: var(--muted); margin: 0 0 16px; }
    .price { font-family: var(--font-serif); font-size: 20px; font-weight: 700; margin-bottom: 20px; }
    .cta { display: inline-flex; align-items: center; justify-content: center; min-height: 46px; padding: 10px 20px; border-radius: 6px; background: var(--accent); color: var(--accent-ink); font-weight: 700; text-decoration: none; }
    .cta:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
    .note { margin-top: 16px; font-size: 13px; color: var(--muted); }
    @media (max-width: 680px) { .card { grid-template-columns: minmax(0, 1fr); } .card img { max-width: 260px; } }
  </style>
</head>
<body>
  <main class="wrap">
    <article class="card">
      <img src="${escapeHtml(mediaUrl)}" alt="${escapeHtml(target.namaProduk)}" width="768" height="1152">
      <div>
        <div class="cat">${escapeHtml(target.kategori)}</div>
        <h1>${escapeHtml(target.namaProduk)}</h1>
        <p class="desc">${escapeHtml(target.pinterestDeskripsiSeo.split("#")[0].trim())}</p>
        <div class="price">${escapeHtml(target.kisaranHarga)}</div>
        <a class="cta" href="${escapeHtml(target.shopeeLink)}" rel="nofollow sponsored noopener" target="_blank">Cek Produk di Shopee</a>
        <p class="note">Tautan di atas adalah tautan Shopee Affiliate resmi. Harga dan stok mengikuti toko Shopee saat ini.</p>
      </div>
    </article>
  </main>
</body>
</html>`;

  return new Response(html, {
    headers: { "Content-Type": "text/html; charset=utf-8" },
  });
}

async function renderStatusHome(env: Env, requestUrl: string): Promise<Response> {
  const queue = await getQueue(env);
  const published = await getPublishedItems(env);
  const baseUrl = getBaseUrl(env, requestUrl);
  const brand = env.BRAND_NAME || "Pilih Rapi";
  const verifyMeta = env.PINTEREST_DOMAIN_VERIFY
    ? `<meta name="p:domain_verify" content="${escapeHtml(env.PINTEREST_DOMAIN_VERIFY)}"/>`
    : "";

  const latestRows = published
    .slice(0, 12)
    .map(
      (item) => `<tr>
        <td><strong>${escapeHtml(item.id)}</strong></td>
        <td><a href="/p/${escapeHtml(item.id.toLowerCase())}">${escapeHtml(item.namaProduk)}</a></td>
        <td>${escapeHtml(item.pinterestBoard)}</td>
        <td>${escapeHtml((item.publishedAt || "").slice(0, 16).replace("T", " "))} UTC</td>
      </tr>`
    )
    .join("");

  const html = `<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  ${verifyMeta}
  <title>${escapeHtml(brand)} — Status Bot 24/7</title>
  <style>
    :root {
      --bg: #F6F1E7;
      --surface: #EFE7D8;
      --surface-strong: #FFFFFF;
      --ink: #1F1D1A;
      --muted: #5E584F;
      --accent: #8C4A27;
      --rule: #D5C9B6;
      --font-serif: Georgia, serif;
      --font-sans: system-ui, -apple-system, sans-serif;
    }
    *, *::before, *::after { box-sizing: border-box; }
    html, body { margin: 0; background: var(--bg); color: var(--ink); font-family: var(--font-sans); line-height: 1.55; overflow-x: clip; }
    .wrap { max-width: 920px; margin: 0 auto; padding: 32px 20px 64px; }
    h1 { font-family: var(--font-serif); font-size: 32px; margin: 0 0 8px; }
    .lead { color: var(--muted); margin: 0 0 24px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin-bottom: 24px; }
    .metric { background: var(--surface); border: 1px solid var(--rule); border-radius: 10px; padding: 16px; }
    .label { font-size: 13px; color: var(--muted); }
    .val { font-family: var(--font-serif); font-size: 28px; font-weight: 700; margin-top: 4px; }
    .box { background: var(--surface-strong); border: 1px solid var(--rule); border-radius: 10px; padding: 20px; margin-bottom: 20px; }
    table { width: 100%; border-collapse: collapse; font-size: 14px; }
    th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--rule); }
    th { color: var(--muted); font-weight: 600; }
    a { color: var(--accent); }
    code { background: var(--bg); padding: 3px 6px; border-radius: 4px; }
  </style>
</head>
<body>
  <main class="wrap">
    <h1>${escapeHtml(brand)} — Cloudflare Bot 24/7</h1>
    <p class="lead">Kontrol harian berjalan lewat Telegram. Jadwal auto-publish otomatis pada 08:00, 13:00, dan 19:00 WIB.</p>
    <section class="grid">
      <div class="metric"><div class="label">Antrean APPROVED_QUEUE</div><div class="val">${queue.length}</div></div>
      <div class="metric"><div class="label">Sudah Terbit (RSS aktif)</div><div class="val">${published.length}</div></div>
    </section>
    <section class="box">
      <h2 style="font-family:var(--font-serif); margin-top:0; font-size:20px;">URL Auto-Publish RSS Pinterest</h2>
      <p style="margin:0;"><code>${escapeHtml(baseUrl)}/pinterest-rss.xml</code></p>
    </section>
    <section class="box">
      <h2 style="font-family:var(--font-serif); margin-top:0; font-size:20px;">Terbit Terbaru</h2>
      ${
        latestRows
          ? `<table><thead><tr><th>ID</th><th>Produk</th><th>Board</th><th>Waktu Terbit</th></tr></thead><tbody>${latestRows}</tbody></table>`
          : `<p style="color:var(--muted); margin:0;">Belum ada produk yang diterbitkan oleh Worker ini.</p>`
      }
    </section>
  </main>
</body>
</html>`;

  return new Response(html, {
    headers: { "Content-Type": "text/html; charset=utf-8" },
  });
}

// ==============================================================================
// WORKER ENTRYPOINT (FETCH + SCHEDULED CRON)
// ==============================================================================

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(request.url);
    const path = url.pathname;

    if (request.method === "GET" && (path === "/" || path === "")) {
      return renderStatusHome(env, request.url);
    }

    if (request.method === "GET" && path === "/pinterest-rss.xml") {
      return renderPinterestRss(env, request.url);
    }

    if (request.method === "GET" && path.startsWith("/p/")) {
      const id = path.slice(3).replace(/\.html$/i, "");
      return renderProductPage(env, id, request.url);
    }

    if (request.method === "GET" && path.startsWith("/media/")) {
      const key = decodeURIComponent(path.slice(7));
      const object = await env.MEDIA_BUCKET.get(key);
      if (!object) {
        return new Response("Media tidak ditemukan.", { status: 404 });
      }
      const headers = new Headers();
      object.writeHttpMetadata(headers);
      headers.set("etag", object.httpEtag);
      headers.set("Cache-Control", "public, max-age=31536000, immutable");
      return new Response(object.body, { headers });
    }

    if (request.method === "POST" && path === "/telegram-webhook") {
      // Validasi secret header opsional jika TELEGRAM_WEBHOOK_SECRET diatur
      if (env.TELEGRAM_WEBHOOK_SECRET) {
        const headerToken = request.headers.get("X-Telegram-Bot-Api-Secret-Token");
        if (headerToken !== env.TELEGRAM_WEBHOOK_SECRET) {
          return new Response("Forbidden", { status: 403 });
        }
      }

      const update = (await request.json()) as TelegramUpdate;
      const actorId = update.message?.from?.id ?? update.callback_query?.from?.id;

      // Whitelist ketat: abaikan pesan dari selain pemilik bot
      if (!isUserAllowed(env, actorId)) {
        return new Response("OK", { status: 200 });
      }

      ctx.waitUntil(
        (async () => {
          try {
            if (update.callback_query) {
              await handleCallbackQuery(env, update.callback_query, request.url);
            } else if (update.message) {
              await handleTelegramMessage(env, update.message, request.url);
            }
          } catch (err) {
            const chatId =
              update.message?.chat.id ??
              update.callback_query?.message?.chat.id ??
              update.callback_query?.from.id;
            if (chatId) {
              await sendTelegramText(env, chatId, `Terjadi kendala: ${String(err).slice(0, 500)}`);
            }
          }
        })()
      );

      return new Response("OK", { status: 200 });
    }

    return new Response("Not Found", { status: 404 });
  },

  async scheduled(controller: ScheduledController, env: Env, ctx: ExecutionContext): Promise<void> {
    ctx.waitUntil(
      (async () => {
        const ownerChatId = (env.ALLOWED_TELEGRAM_USER_ID || "").split(",")[0].trim();
        try {
          const result = await publishNextApprovedItem(env, `Cron ${controller.cron}`);
          if (!result.published && controller.cron === "0 1 * * *" && ownerChatId) {
            // Jam 08:00 WIB: ingatkan pemilik jika antrean kosong
            await sendTelegramText(
              env,
              ownerChatId,
              "Selamat pagi! Antrean APPROVED_QUEUE sedang kosong.\nKirim 1 foto produk + link Shopee (https://s.shopee.co.id/...) + nama & harga hari ini agar jadwal 13:00 dan 19:00 WIB tetap terisi."
            );
          }
        } catch (err) {
          if (ownerChatId) {
            await sendTelegramText(
              env,
              ownerChatId,
              `Auto-publisher gagal pada jadwal ${controller.cron}:\n${String(err).slice(0, 500)}`
            );
          }
        }
      })()
    );
  },
};
