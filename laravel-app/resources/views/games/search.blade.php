<x-app-layout>
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">

        {{-- Page header --}}
        <div class="mb-8">
            <h1 class="text-3xl font-bold mb-4" style="color: var(--text-primary);">
                @if ($query)
                    Search Results for <span style="color: #1a9fff;">"{{ $query }}"</span>
                @else
                    Browse Games
                @endif
            </h1>

            {{-- Search form --}}
            <form action="{{ route('games.search') }}" method="GET" role="search" class="flex max-w-xl">
                <label for="browse-search" class="sr-only">Search games</label>
                <input id="browse-search"
                       type="search"
                       name="q"
                       value="{{ $query }}"
                       placeholder="Search for a game…"
                       class="flex-1 px-4 py-2.5 rounded-l text-sm border-y border-l focus:outline-none"
                       style="background-color: var(--bg-card); border-color: var(--border-color); color: var(--text-primary);"
                       aria-label="Search games">
                <button type="submit"
                        class="px-5 py-2.5 rounded-r text-sm font-medium"
                        style="background-color: #1a9fff; color: #ffffff;">
                    Search
                </button>
            </form>

            @if ($query && !empty($results))
                <p class="mt-3 text-sm" style="color: var(--text-dim);">
                    Found {{ count($results) }} result{{ count($results) !== 1 ? 's' : '' }}
                </p>
            @endif
        </div>

        {{-- Results --}}
        @if ($query)
            <x-game-grid :games="$results"
                         empty-message="No games found for &quot;{{ $query }}&quot;."
                         empty-subtext="Try a different search term or browse popular games." />
        @else
            {{-- No query yet — prompt the user --}}
            <div class="flex flex-col items-center justify-center py-20 text-center">
                <svg class="h-16 w-16 mb-4 opacity-30" fill="none" stroke="currentColor" viewBox="0 0 24 24"
                     aria-hidden="true" style="color: var(--text-dim);">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                          d="M21 21l-4.35-4.35M17 11A6 6 0 1 1 5 11a6 6 0 0 1 12 0z"/>
                </svg>
                <p class="text-lg font-semibold" style="color: var(--text-primary);">Search for a game above</p>
                <p class="mt-1 text-sm" style="color: var(--text-dim);">Enter a title to find games in the catalogue.</p>
            </div>
        @endif

    </div>
</x-app-layout>
