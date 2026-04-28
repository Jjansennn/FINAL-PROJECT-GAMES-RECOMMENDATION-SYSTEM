<x-app-layout>
    {{-- Hero banner --}}
    <section class="relative overflow-hidden py-16 px-4" style="background: linear-gradient(180deg, var(--hero-bg-top) 0%, var(--hero-bg-bottom) 100%); border-bottom: 1px solid var(--border-color);">
        <div class="max-w-7xl mx-auto text-center">
            <h1 class="text-4xl sm:text-5xl font-bold mb-4" style="color: var(--text-primary);">
                Discover Your Next Favourite Game
            </h1>
            <p class="text-lg mb-8 max-w-2xl mx-auto" style="color: var(--text-dim);">
                Personalised recommendations powered by machine learning — content-based, collaborative, and hybrid models.
            </p>
            <form action="{{ route('games.search') }}" method="GET" role="search" class="flex justify-center">
                <label for="hero-search" class="sr-only">Search games</label>
                <input id="hero-search"
                       type="search"
                       name="q"
                       placeholder="Search for a game…"
                       class="w-full max-w-md px-4 py-3 rounded-l text-sm border-y border-l focus:outline-none"
                       style="background-color: var(--bg-card); border-color: var(--border-color); color: var(--text-primary);"
                       aria-label="Search games">
                <button type="submit"
                        class="px-6 py-3 rounded-r text-sm font-semibold"
                        style="background-color: #1a9fff; color: #ffffff;">
                    Search
                </button>
            </form>
        </div>
    </section>

    {{-- Popular games section --}}
    <section class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
        <div class="flex items-center justify-between mb-6">
            <h2 class="text-2xl font-bold" style="color: var(--text-primary);">Popular Games</h2>
            <a href="{{ route('games.search') }}"
               class="text-sm font-medium transition-colors duration-150"
               style="color: #1a9fff;"
               onmouseover="this.style.color='#66c0f4'"
               onmouseout="this.style.color='#1a9fff'">
                Browse all →
            </a>
        </div>

        @if (session('warning'))
            <div class="mb-4 px-4 py-3 rounded text-sm" style="background-color: #4a3000; color: #f0c040;">
                {{ session('warning') }}
            </div>
        @endif

        <x-game-grid :games="$popularGames"
                     :interacted-ids="$interactedIds ?? []"
                     empty-message="Popular games are currently unavailable."
                     empty-subtext="The recommendation engine may be starting up. Please try again shortly." />
    </section>

    {{-- CTA for guests --}}
    @guest
        <section class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-16">
            <div class="rounded-lg p-8 text-center" style="background-color: var(--bg-card); border: 1px solid var(--border-color);">
                <h3 class="text-xl font-bold mb-2" style="color: var(--text-primary);">Get Personalised Recommendations</h3>
                <p class="mb-6" style="color: var(--text-dim);">
                    Create a free account to receive game recommendations tailored to your taste.
                </p>
                <div class="flex justify-center space-x-4">
                    <a href="{{ route('register') }}"
                       class="px-6 py-2.5 rounded font-medium transition-colors duration-150"
                       style="background-color: #1a9fff; color: #ffffff;"
                       onmouseover="this.style.backgroundColor='#66c0f4'"
                       onmouseout="this.style.backgroundColor='#1a9fff'">
                        Create Account
                    </a>
                    <a href="{{ route('login') }}"
                       class="px-6 py-2.5 rounded font-medium border transition-colors duration-150"
                       style="border-color: var(--border-color); color: var(--text-dim);"
                       onmouseover="this.style.color='var(--text-primary)'; this.style.borderColor='var(--text-dim)';"
                       onmouseout="this.style.color='var(--text-dim)'; this.style.borderColor='var(--border-color)';">
                        Sign In
                    </a>
                </div>
            </div>
        </section>
    @endguest
</x-app-layout>
