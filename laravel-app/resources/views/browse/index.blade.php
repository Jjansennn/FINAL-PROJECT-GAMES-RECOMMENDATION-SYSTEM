<x-app-layout>
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">

        {{-- Page title --}}
        <h1 class="text-2xl font-bold mb-6" style="color: var(--text-primary);">Browse Games</h1>

        {{-- Onboarding banner: shown to authenticated users who have no interactions yet --}}
        @auth
            @if ($interactionCount === 0)
                <div class="mb-6 px-4 py-3 rounded-lg text-sm"
                     style="background-color: var(--bg-card); border: 1px solid var(--accent); color: var(--text-primary);"
                     role="status">
                    🎮 Play or buy games to personalise your recommendations.
                </div>
            @endif
        @endauth

        {{-- Tab navigation --}}
        @php
            $tabs = [
                'top'      => 'Top Rated',
                'free'     => 'Free to Play',
                'new'      => 'New Releases',
                'category' => 'Browse by Category',
            ];
        @endphp

        <div class="flex flex-wrap gap-1 mb-6 border-b" style="border-color: var(--border-color);" role="tablist" aria-label="Browse filters">
            @foreach ($tabs as $key => $label)
                <a href="{{ route('browse.index', ['tab' => $key]) }}"
                   class="px-4 py-2 text-sm font-medium transition-colors duration-150 -mb-px
                          {{ $activeTab === $key ? 'border-b-2' : '' }}"
                   style="{{ $activeTab === $key
                       ? 'color: #1a9fff; border-color: #1a9fff;'
                       : 'color: var(--text-dim);' }}"
                   role="tab"
                   aria-selected="{{ $activeTab === $key ? 'true' : 'false' }}"
                   aria-current="{{ $activeTab === $key ? 'page' : 'false' }}">
                    {{ $label }}
                </a>
            @endforeach
        </div>

        {{-- Category selector — only visible on the "Browse by Category" tab --}}
        @if ($activeTab === 'category')
            <div class="mb-6">
                <form method="GET" action="{{ route('browse.index') }}" class="flex items-center gap-3">
                    <input type="hidden" name="tab" value="category">

                    <label for="category-select" class="text-sm font-medium shrink-0" style="color: var(--text-primary);">
                        Genre / Tag
                    </label>

                    <select id="category-select"
                            name="category"
                            onchange="this.form.submit()"
                            class="flex-1 max-w-xs px-3 py-2 rounded text-sm focus:outline-none focus:ring-2"
                            style="background-color: var(--bg-card); border: 1px solid var(--border-color); color: var(--text-primary);"
                            aria-label="Select a game category">
                        <option value="">— Select a category —</option>
                        @foreach ($categories as $cat)
                            <option value="{{ $cat['tag'] }}"
                                    {{ $category === $cat['tag'] ? 'selected' : '' }}>
                                {{ $cat['tag'] }} ({{ $cat['count'] }})
                            </option>
                        @endforeach
                    </select>

                    {{-- Fallback submit for users without JS --}}
                    <noscript>
                        <button type="submit"
                                class="px-4 py-2 rounded text-sm font-medium"
                                style="background-color: #1a9fff; color: #ffffff;">
                            Go
                        </button>
                    </noscript>
                </form>
            </div>
        @endif

        {{-- Results area --}}
        @if (!empty($games))
            {{-- Result count --}}
            <p class="text-sm mb-4" style="color: var(--text-dim);">
                Showing {{ count($games) }} game{{ count($games) !== 1 ? 's' : '' }}
                @if ($activeTab === 'category' && $category !== '')
                    in <span class="font-medium" style="color: var(--text-primary);">{{ $category }}</span>
                @endif
            </p>

            <x-game-grid :games="$games" :interacted-ids="$interactedIds ?? []" />

        @elseif ($activeTab === 'category' && $category === '')
            {{-- Category tab with no selection yet — prompt the user --}}
            <div class="flex flex-col items-center justify-center py-20 text-center" role="status">
                <svg class="h-14 w-14 mb-4 opacity-30" fill="none" stroke="currentColor" viewBox="0 0 24 24"
                     aria-hidden="true" style="color: var(--text-dim);">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                          d="M4 6h16M4 10h16M4 14h8M4 18h8"/>
                </svg>
                <p class="text-base font-semibold" style="color: var(--text-primary);">Select a category above to browse games.</p>
            </div>

        @else
            {{-- No results for the current filter / category --}}
            <x-game-grid :games="[]"
                         :interacted-ids="$interactedIds ?? []"
                         emptyMessage="No games found."
                         emptySubtext="{{ $activeTab === 'category'
                             ? 'No games matched the selected category. Try a different one.'
                             : 'No games are available for this filter right now.' }}" />
        @endif

    </div>
</x-app-layout>
