/**
 * Home page (/): hero text + the Book Agent chat.
 */
import ChatPanel from "@/components/chat/ChatPanel";
import ShelfHero from "@/components/chat/ShelfHero";

export default function Home() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 pt-10 sm:px-6 sm:pt-14">
      <section className="mb-8 grid items-end gap-8 md:grid-cols-[1fr_auto]">
        <div className="max-w-2xl">
          <h1 className="text-4xl font-semibold sm:text-5xl">Ask your library anything.</h1>
          <p className="mt-4 max-w-xl text-lg leading-relaxed text-muted">
            Chat with the configured AI provider, explore your catalogue, run semantic search, summarize text, and ask questions grounded in your library.
          </p>
        </div>
        <ShelfHero className="w-60 sm:w-72" />
      </section>

      <ChatPanel />
    </div>
  );
}
