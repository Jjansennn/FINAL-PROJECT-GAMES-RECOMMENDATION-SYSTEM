<!DOCTYPE html>
<html lang="{{ str_replace('_', '-', app()->getLocale()) }}">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <meta name="csrf-token" content="{{ csrf_token() }}">

        <title>{{ config('app.name', 'GameHub') }} — Steam-Inspired Game Recommender</title>

        <!-- Fonts -->
        <link rel="preconnect" href="https://fonts.bunny.net">
        <link href="https://fonts.bunny.net/css?family=figtree:400,500,600,700&display=swap" rel="stylesheet" />

        <!-- Anti-FOUT: apply theme class before CSS renders -->
        <script>
            (function() {
                try {
                    var theme = localStorage.getItem('gamehub-theme') || 'dark';
                    document.documentElement.classList.add(theme);
                } catch(e) {}
            })();
        </script>

        <!-- Scripts -->
        @vite(['resources/css/app.css', 'resources/js/app.js'])

        <script>
            /**
             * Record a play or buy interaction for the authenticated user.
             *
             * @param {HTMLButtonElement} btn  The button that was clicked.
             *                                 Must have data-app-id and data-action attributes.
             */
            async function recordInteraction(btn) {
                const appId  = btn.dataset.appId;
                const action = btn.dataset.action;

                // Disable immediately to prevent double-submission
                btn.disabled = true;
                btn.style.opacity = '0.5';

                // Find the nearest message span (sibling or #detail-interaction-msg)
                const msgSpan = btn.nextElementSibling
                    || document.getElementById('detail-interaction-msg');

                const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content ?? '';

                try {
                    const response = await fetch('/interactions', {
                        method:  'POST',
                        headers: {
                            'Content-Type':  'application/json',
                            'Accept':        'application/json',
                            'X-CSRF-TOKEN':  csrfToken,
                        },
                        body: JSON.stringify({ app_id: appId, action: action }),
                    });

                    if (response.ok) {
                        localStorage.setItem('gamehub_recs_stale', '1');
                        if (msgSpan) {
                            msgSpan.textContent = 'Added to your play history — your recommendations have been updated.';
                            msgSpan.style.color = '#57cbde';
                        }
                        // Keep button disabled — interaction already recorded
                    } else {
                        throw new Error('Server returned ' + response.status);
                    }
                } catch (err) {
                    if (msgSpan) {
                        msgSpan.textContent = 'Could not record interaction. Please try again.';
                        msgSpan.style.color = '#f04040';
                    }
                    // Re-enable so the user can retry
                    btn.disabled = false;
                    btn.style.opacity = '1';
                }
            }
        </script>


    </head>
    <body class="font-sans antialiased min-h-screen" style="background-color: var(--bg-primary); color: var(--text-primary);">

        {{-- Flash messages --}}
        @if (session('warning'))
            <div class="w-full text-center py-2 text-sm font-medium" style="background-color: #4a3000; color: #f0c040;">
                {{ session('warning') }}
            </div>
        @endif
        @if (session('error'))
            <div class="w-full text-center py-2 text-sm font-medium" style="background-color: #4a0000; color: #f04040;">
                {{ session('error') }}
            </div>
        @endif

        {{-- Navigation --}}
        @include('layouts.navigation')

        {{-- Page Content --}}
        <main class="min-h-screen" style="background-color: var(--bg-primary);">
            {{ $slot }}
        </main>

        {{-- Footer --}}
        <footer class="mt-16 py-8 border-t" style="background-color: var(--bg-nav); border-color: var(--border-color);">
            <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 text-center text-sm" style="color: var(--text-dim);">
                <p>&copy; {{ date('Y') }} {{ config('app.name', 'GameHub') }} — A Steam-Inspired Game Recommender System</p>
                <p class="mt-1">Powered by Flask ML API &amp; Laravel</p>
            </div>
        </footer>

    </body>
</html>
