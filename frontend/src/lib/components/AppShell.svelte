<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { authUser, clearAuth, getStoredToken } from '#lib/auth';
	import { theme } from '#lib/theme';
	import Antigravity from './Antigravity.svelte';
	import ThemeToggle from './ThemeToggle.svelte';

	type NavKey = 'home' | 'new' | 'library' | 'path' | 'progress' | 'settings';

	let {
		active = 'home',
		children
	}: {
		active?: NavKey;
		children: import('svelte').Snippet;
	} = $props();

	let ready = $state(false);
	let showLogout = $state(false);

	onMount(() => {
		if (!getStoredToken()) {
			goto('/login');
			return;
		}
		ready = true;
	});

	function signOut() {
		clearAuth();
		goto('/');
	}

	const navItems: { key: NavKey; label: string; href: string; icon: string }[] = [
		{ key: 'home', label: 'Home', href: '/dashboard', icon: 'M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1h-4.5v-6h-5v6H5a1 1 0 0 1-1-1v-9.5Z' },
		{ key: 'new', label: 'New Lesson', href: '/new', icon: 'M12 5v14M5 12h14' },
		{ key: 'library', label: 'My Library', href: '/library', icon: 'M5 4h4v16H5zM13 4h6v16h-6z' },
		{ key: 'path', label: 'Learning Path', href: '/path', icon: 'M6 18a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm12-6a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM9 15l6-6' },
		{ key: 'progress', label: 'Progress & Reports', href: '/progress', icon: 'M5 19V9M12 19V5M19 19v-7' },
		{ key: 'settings', label: 'Settings', href: '/settings', icon: 'M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4Zm8-3.2a8 8 0 0 0-.14-1.5l2-1.55-2-3.46-2.35.95a8 8 0 0 0-2.6-1.5L14.5 2h-4l-.4 2.94a8 8 0 0 0-2.6 1.5L5.14 5.5l-2 3.46 2 1.55a8 8 0 0 0 0 3l-2 1.55 2 3.46 2.36-.95a8 8 0 0 0 2.6 1.5L10.5 22h4l.4-2.94a8 8 0 0 0 2.6-1.5l2.36.95 2-3.46-2-1.55c.1-.49.14-.99.14-1.5Z' }
	];
</script>

<svelte:head>
	<title>Gurukul AI</title>
</svelte:head>

<div class="shell">
	<div class="shell-antigravity" aria-hidden="true">
		<Antigravity
			colors={$theme === 'dark'
				? ['#b6cbff', '#8fb0ff', '#dce8f5']
				: ['#2a3550', '#6b7ea8', '#b6cbff']}
			count={900}
			magnetRadius={9}
			ringRadius={7}
			particleSize={0.8}
			fieldStrength={10}
			ambient={0.26}
			autoAnimate={true}
			lightMode={$theme !== 'dark'}
			opacity={$theme === 'dark' ? 0.85 : 0.6}
		/>
	</div>

	<aside class="sidebar">
		<a class="brand" href="/dashboard" aria-label="Gurukul AI dashboard">
			<span class="brand-mark">
				<img src="/figma/landing-mark.svg" alt="" width="14" height="14" />
			</span>
			<span class="brand-name">Gurukul AI</span>
		</a>

		<nav class="nav" aria-label="Main navigation">
			{#each navItems as item (item.key)}
				<a
					class="nav-item"
					class:is-active={active === item.key}
					href={item.href}
					aria-current={active === item.key ? 'page' : undefined}
				>
					<svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
						<path d={item.icon} stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
					</svg>
					<span>{item.label}</span>
				</a>
			{/each}
		</nav>

		<div class="sidebar-footer">
			{#if $authUser}
				<div class="user">
					<span class="avatar">{$authUser.full_name?.[0] ?? $authUser.email[0] ?? 'G'}</span>
					<span class="user-copy">
						<span class="user-name">{$authUser.full_name || 'Learner'}</span>
						<span class="user-email">{$authUser.email}</span>
					</span>
				</div>
			{/if}
			<button class="nav-item logout" type="button" onclick={() => (showLogout = true)}>
				<svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
					<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 8l-4 4 4 4M6 12h9" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
				</svg>
				<span>Log out</span>
			</button>
		</div>
	</aside>

	<div class="main">
		<header class="topbar">
			<div class="topbar-title">
				<span class="wf-eyebrow">Your learning space</span>
			</div>
			<div class="topbar-actions">
				<ThemeToggle />
				<a class="wf-btn wf-btn-primary" href="/new">New lesson</a>
			</div>
		</header>

		<main class="content">
			{#if ready}
				{@render children()}
			{/if}
		</main>
	</div>

	{#if showLogout}
		<div class="wf-backdrop" role="presentation" onclick={() => (showLogout = false)}>
			<div
				class="wf-modal"
				role="dialog"
				aria-modal="true"
				aria-labelledby="logout-title"
				tabindex="-1"
				onclick={(event) => event.stopPropagation()}
				onkeydown={(event) => event.key === 'Escape' && (showLogout = false)}
			>
				<p class="wf-eyebrow">Log out</p>
				<h2 id="logout-title" class="wf-modal-title">Leaving already?</h2>
				<p class="wf-modal-copy">
					Your lessons, quiz scores, and progress are saved. You can pick up right where you left off.
				</p>
				<div class="wf-modal-actions">
					<button class="wf-btn wf-btn-ghost" type="button" onclick={() => (showLogout = false)}>
						Stay
					</button>
					<button class="wf-btn wf-btn-primary" type="button" onclick={signOut}>Log out</button>
				</div>
			</div>
		</div>
	{/if}
</div>

<style>
	.shell {
		min-height: 100vh;
		background: var(--bg);
		color: var(--text);
		display: grid;
		grid-template-columns: 248px minmax(0, 1fr);
		position: relative;
		overflow-x: hidden;
	}
	.shell-antigravity {
		position: fixed;
		inset: 0;
		z-index: 0;
		pointer-events: none;
	}
	.sidebar {
		position: sticky;
		top: 0;
		height: 100vh;
		padding: 26px 18px;
		display: flex;
		flex-direction: column;
		gap: 26px;
		border-right: 1px solid var(--border);
		background: color-mix(in srgb, var(--bg-surface) 82%, transparent);
		backdrop-filter: blur(10px);
		z-index: 2;
	}
	.brand {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		padding: 0 8px;
	}
	.brand-mark {
		width: 32px;
		height: 32px;
		border-radius: 9999px;
		background: var(--brand-mark-bg);
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}
	.brand-mark img {
		width: 14.4px;
		height: 14.4px;
		filter: var(--brand-mark-fg-filter);
	}
	.brand-name {
		font-size: 18px;
		font-weight: 700;
		letter-spacing: -0.4px;
		color: var(--text);
		white-space: nowrap;
	}
	.nav {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.nav-item {
		display: flex;
		align-items: center;
		gap: 11px;
		padding: 10px 12px;
		border-radius: 12px;
		font-size: 14px;
		font-weight: 600;
		color: var(--text-muted);
		text-decoration: none;
		transition: background 0.15s ease, color 0.15s ease;
	}
	.nav-item:hover {
		background: var(--bg-surface-2);
		color: var(--text);
	}
	.nav-item.is-active {
		background: var(--accent-soft);
		color: var(--text);
	}
	.sidebar-footer {
		margin-top: auto;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}
	.user {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 10px;
		border-radius: 14px;
		background: var(--bg-surface-2);
		border: 1px solid var(--border);
		min-width: 0;
	}
	.avatar {
		width: 34px;
		height: 34px;
		border-radius: 9999px;
		background: var(--accent);
		color: var(--accent-contrast);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 14px;
		font-weight: 700;
		text-transform: uppercase;
		flex-shrink: 0;
	}
	.user-copy {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.user-name {
		font-size: 13px;
		font-weight: 700;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.user-email {
		font-size: 11px;
		color: var(--text-subtle);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.logout {
		width: 100%;
		text-align: left;
	}
	.main {
		position: relative;
		z-index: 1;
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.topbar {
		height: 76px;
		padding: 0 34px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		border-bottom: 1px solid var(--border);
		background: color-mix(in srgb, var(--bg) 78%, transparent);
		backdrop-filter: blur(10px);
		position: sticky;
		top: 0;
		z-index: 3;
	}
	.topbar-actions {
		display: flex;
		align-items: center;
		gap: 10px;
	}
	.content {
		flex: 1;
		width: 100%;
		max-width: 1240px;
		margin: 0 auto;
		padding: 32px 34px 72px;
	}
	@media (max-width: 900px) {
		.shell {
			grid-template-columns: 1fr;
		}
		.sidebar {
			position: relative;
			height: auto;
			flex-direction: row;
			align-items: center;
			padding: 12px 16px;
			border-right: 0;
			border-bottom: 1px solid var(--border);
			gap: 16px;
			overflow-x: auto;
		}
		.nav {
			flex-direction: row;
			gap: 2px;
		}
		.nav-item span {
			display: none;
		}
		.nav-item {
			padding: 10px;
		}
		.sidebar-footer {
			margin-top: 0;
			flex-direction: row;
			margin-left: auto;
		}
		.user,
		.logout span {
			display: none;
		}
		.topbar {
			padding: 0 18px;
			height: 64px;
		}
		.content {
			padding: 24px 18px 56px;
		}
	}
</style>
