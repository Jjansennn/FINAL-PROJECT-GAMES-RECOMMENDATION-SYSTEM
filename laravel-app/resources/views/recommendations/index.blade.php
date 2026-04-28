<x-app-layout>
    <script>
        (function() {
            if (localStorage.getItem('gamehub_recs_stale') === '1') {
                localStorage.removeItem('gamehub_recs_stale');
                location.reload();
            }
        })();
    </script>
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">

        {{-- Page header --}}
        <div class="mb-8">
            <h1 class="text-3xl font-bold mb-1" style="color: var(--text-primary);">My Recommendations</h1>
            <p class="text-sm" style="color: var(--text-dim);">
                Personalised picks for <span style="color: var(--text-primary);">{{ auth()->user()->name }}</span>
                — powered by our hybrid recommendation engine.
            </p>
        </div>

        @if ($isPersonalised)
            {{-- ✅ Personalised recommendations available --}}
            @if ($interactionCount > 0)
                {{-- Activity label: shown when the user has recorded interactions --}}
                <div class="mb-6 flex items-center gap-2 px-4 py-3 rounded text-sm"
                     style="background-color: #1a3a1a; color: #4caf50; border: 1px solid #2e5e2e;">
                    <svg class="h-4 w-4 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                              d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
                    </svg>
                    <span>
                        Based on your activity
                        ({{ $interactionCount }} interaction{{ $interactionCount === 1 ? '' : 's' }})
                        &mdash;
                        <a href="{{ route('history.index') }}"
                           style="color: #1a9fff; text-decoration: underline;">View your full history</a>
                    </span>
                </div>
            @else
                {{-- No-interactions prompt: encourage the user to browse --}}
                <div class="mb-6 px-4 py-3 rounded text-sm"
                     style="background-color: var(--bg-card); border: 1px solid var(--accent); color: var(--text-primary);">
                    You haven't played or bought any games yet.
                    <a href="{{ route('browse.index') }}"
                       style="color: #1a9fff; text-decoration: underline;">Browse games</a>
                    to personalise your recommendations.
                </div>
            @endif

            <x-game-grid
                :games="$recommendations"
                :interacted-ids="$interactedIds ?? []"
                :skeleton-count="10"
                empty-message="No personalised recommendations yet."
                empty-subtext="Browse some games or check back later — the recommendation engine needs a moment to warm up." />

            <div class="mt-10 text-center">
                <p class="text-sm mb-3" style="color: var(--text-dim);">Looking for more?</p>
                <a href="{{ route('games.search') }}"
                   class="inline-block px-6 py-2.5 rounded font-medium text-sm transition-colors duration-150"
                   style="background-color: var(--border-color); color: var(--text-primary); border: 1px solid var(--border-color);"
                   onmouseover="this.style.backgroundColor='var(--bg-nav)'"
                   onmouseout="this.style.backgroundColor='var(--border-color)'">
                    Browse All Games
                </a>
            </div>

        @elseif (!empty($fallbackGames))
            {{-- 🔄 Flask API unavailable — show popular games as demo --}}
            <div class="mb-6 px-4 py-4 rounded text-sm" style="background-color: var(--bg-card); border: 1px solid var(--border-color);">
                <div class="flex items-start gap-3">
                    <svg class="h-5 w-5 shrink-0 mt-0.5" style="color: #1a9fff;" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                              d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
                    </svg>
                    <div>
                        <p class="font-medium mb-1" style="color: var(--text-primary);">How personalised recommendations work</p>
                        <p style="color: var(--text-dim);">
                            Our AI engine analyses your game interactions to suggest titles you'll love.
                            It combines <strong style="color: var(--text-primary);">collaborative filtering</strong>
                            (what users with similar taste enjoy) and
                            <strong style="color: var(--text-primary);">content-based analysis</strong>
                            (game tags, descriptions, and genres).
                        </p>
                        <p class="mt-2" style="color: var(--text-dim);">
                            The recommendation engine is currently warming up. In the meantime, here are
                            the <strong style="color: var(--text-primary);">most popular games</strong> on the platform:
                        </p>
                    </div>
                </div>
            </div>

            <div class="mb-8 grid grid-cols-1 md:grid-cols-3 gap-4">
                <div class="p-4 rounded" style="background-color: var(--bg-card); border: 1px solid var(--border-color);">
                    <div class="flex items-center gap-2 mb-2">
                        <svg class="h-5 w-5" style="color: #1a9fff;" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                  d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0z"/>
                        </svg>
                        <span class="text-sm font-semibold" style="color: var(--text-primary);">Collaborative Filtering</span>
                    </div>
                    <p class="text-xs" style="color: var(--text-dim);">
                        Finds users with similar gaming taste and recommends what they enjoyed.
                        Uses SVD matrix factorisation on millions of interactions.
                    </p>
                </div>
                <div class="p-4 rounded" style="background-color: var(--bg-card); border: 1px solid var(--border-color);">
                    <div class="flex items-center gap-2 mb-2">
                        <svg class="h-5 w-5" style="color: #1a9fff;" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                  d="M7 7h.01M7 3h5c.512 0 1.024.195 1.414.586l7 7a2 2 0 010 2.828l-7 7a2 2 0 01-2.828 0l-7-7A1.994 1.994 0 013 12V7a4 4 0 014-4z"/>
                        </svg>
                        <span class="text-sm font-semibold" style="color: var(--text-primary);">Content-Based Analysis</span>
                    </div>
                    <p class="text-xs" style="color: var(--text-dim);">
                        Analyses game tags, genres, and descriptions using TF-IDF and cosine similarity
                        to find games matching your preferred style.
                    </p>
                </div>
                <div class="p-4 rounded" style="background-color: var(--bg-card); border: 1px solid var(--border-color);">
                    <div class="flex items-center gap-2 mb-2">
                        <svg class="h-5 w-5" style="color: #1a9fff;" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                  d="M9 3v2m6-2v2M9 19v2m6-2v2M5 9H3m2 6H3m18-6h-2m2 6h-2M7 19h10a2 2 0 002-2V7a2 2 0 00-2-2H7a2 2 0 00-2 2v10a2 2 0 002 2zM9 9h6v6H9V9z"/>
                        </svg>
                        <span class="text-sm font-semibold" style="color: var(--text-primary);">Hybrid Engine</span>
                    </div>
                    <p class="text-xs" style="color: var(--text-dim);">
                        Combines both methods with equal weighting (50/50) after min-max normalisation
                        for the most accurate personalised results.
                    </p>
                </div>
            </div>

            <h2 class="text-xl font-semibold mb-4" style="color: var(--text-primary);">🔥 Trending & Popular Games</h2>

            <x-game-grid
                :games="$fallbackGames"
                :interacted-ids="$interactedIds ?? []"
                :skeleton-count="20"
                empty-message="No games available right now."
                empty-subtext="Please check back later." />

        @else
            {{-- ❌ Both personalised and popular games unavailable --}}
            <div class="flex flex-col items-center justify-center py-20 text-center">
                <svg class="h-16 w-16 mb-4" style="color: #2a475e;" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                          d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
                </svg>
                <h2 class="text-xl font-semibold mb-2" style="color: var(--text-primary);">Recommendation Engine Offline</h2>
                <p class="text-sm max-w-md mb-6" style="color: var(--text-dim);">
                    The AI recommendation service is currently unavailable. This usually means the
                    Flask API server needs to be started. Please run <code class="px-1 py-0.5 rounded text-xs"
                    style="background-color: var(--bg-card); color: #1a9fff;">python api/app.py</code> and refresh.
                </p>
                <a href="{{ route('home') }}"
                   class="inline-block px-6 py-2.5 rounded font-medium text-sm transition-colors duration-150"
                   style="background-color: #1a9fff; color: #ffffff;"
                   onmouseover="this.style.backgroundColor='#66c0f4'"
                   onmouseout="this.style.backgroundColor='#1a9fff'">
                    Back to Home
                </a>
            </div>
        @endif

    </div>
</x-app-layout>
