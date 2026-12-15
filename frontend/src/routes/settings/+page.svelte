<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { authUser, clearAuth, getStoredToken } from '#lib/auth';
	import { setTheme, theme, type Theme } from '#lib/theme';
	import AppShell from '#lib/components/AppShell.svelte';

	let confirmSignOut = $state(false);

	const email = $derived($authUser?.email ?? '');
	const name = $derived($authUser?.full_name || 'Learner');

	function choose(value: Theme) {
		setTheme(value);
	}

	function signOut() {
		clearAuth();
		goto('/');
	}

	onMount(() => {
		if (!getStoredToken()) {
			goto('/login');
		}
	});
</script>

<svelte:head>
	<title>Gurukul AI — Settings</title>
</svelte:head>

<AppShell active="settings">
	<header class="head">
		<p class="wf-eyebrow">Settings</p>
		<h1 class="wf-title">Make Gurukul AI feel like yours</h1>
		<p class="wf-subtitle">Control how lessons look and manage your account.</p>
	</header>

	<div class="sections">
		<section class="wf-card">
			<h2 class="wf-section-title">Appearance</h2>
			<p class="wf-small">Your choice is remembered on this device.</p>
			<div class="themes" role="radiogroup" aria-label="Theme">
				<button
					class="theme-option"
					class:is-active={$theme === 'light'}
					type="button"
					role="radio"
					aria-checked={$theme === 'light'}
					onclick={() => choose('light')}
				>
					<span class="swatch swatch-light" aria-hidden="true"></span>
					<span>
						<span class="theme-name">Light</span>
						<span class="wf-small">Bright and crisp for daytime study.</span>
					</span>
					{#if $theme === 'light'}<span class="check" aria-hidden="true">✓</span>{/if}
				</button>
				<button
					class="theme-option"
					class:is-active={$theme === 'dark'}
					type="button"
					role="radio"
					aria-checked={$theme === 'dark'}
					onclick={() => choose('dark')}
				>
					<span class="swatch swatch-dark" aria-hidden="true"></span>
					<span>
						<span class="theme-name">Dark</span>
						<span class="wf-small">Easy on the eyes for late-night revision.</span>
					</span>
					{#if $theme === 'dark'}<span class="check" aria-hidden="true">✓</span>{/if}
				</button>
			</div>
		</section>

		<section class="wf-card">
			<h2 class="wf-section-title">Account</h2>
			<div class="account">
				<span class="avatar" aria-hidden="true">{name[0]?.toUpperCase() ?? 'G'}</span>
				<div class="account-copy">
					<p class="account-name">{name}</p>
					<p class="wf-small">{email || 'Signed in'}</p>
				</div>
				{#if $authUser?.is_superuser}
					<span class="wf-badge wf-badge-completed">Admin</span>
				{/if}
			</div>
			<div class="actions">
				<button class="wf-btn wf-btn-danger" type="button" onclick={() => (confirmSignOut = true)}>
					Sign out
				</button>
			</div>
		</section>

		<section class="wf-card">
			<h2 class="wf-section-title">Learning defaults</h2>
			<p class="wf-small">
				Lesson defaults are chosen per plan in the
				<a href="/new">New Lesson studio</a> — level, time, language, and teaching style stay with that plan.
			</p>
			<div class="defaults">
				<div class="default">
					<span class="default-label">Quizzes per lesson</span>
					<span class="default-value">3–5 sets · 30 questions each</span>
				</div>
				<div class="default">
					<span class="default-label">Progress saving</span>
					<span class="default-value">Automatic, every few seconds</span>
				</div>
				<div class="default">
					<span class="default-label">Materials</span>
					<span class="default-value">Up to 3 per lesson · PDF, DOCX, PPTX</span>
				</div>
			</div>
		</section>
	</div>

	{#if confirmSignOut}
		<div class="wf-backdrop" role="presentation" onclick={() => (confirmSignOut = false)}>
			<div
				class="wf-modal"
				role="dialog"
				aria-modal="true"
				aria-labelledby="settings-logout-title"
				tabindex="-1"
				onclick={(event) => event.stopPropagation()}
				onkeydown={(event) => event.key === 'Escape' && (confirmSignOut = false)}
			>
				<p class="wf-eyebrow">Log out</p>
				<h2 id="settings-logout-title" class="wf-modal-title">Leaving already?</h2>
				<p class="wf-modal-copy">
					Your lessons, quiz scores, and progress are saved. You can pick up right where you left off.
				</p>
				<div class="wf-modal-actions">
					<button class="wf-btn wf-btn-ghost" type="button" onclick={() => (confirmSignOut = false)}>
						Stay
					</button>
					<button class="wf-btn wf-btn-primary" type="button" onclick={signOut}>Log out</button>
				</div>
			</div>
		</div>
	{/if}
</AppShell>

<style>
	.head {
		margin-bottom: 22px;
		max-width: 680px;
	}
	.head .wf-subtitle {
		margin-top: 8px;
	}
	.sections {
		display: flex;
		flex-direction: column;
		gap: 14px;
		max-width: 820px;
	}
	.themes {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 12px;
		margin-top: 14px;
	}
	.theme-option {
		display: flex;
		align-items: center;
		gap: 12px;
		text-align: left;
		padding: 14px;
		border-radius: 14px;
		border: 1px solid var(--border);
		background: var(--bg-surface-2);
		transition: border-color 0.15s ease, background 0.15s ease;
	}
	.theme-option:hover {
		border-color: var(--border-strong);
	}
	.theme-option.is-active {
		border-color: var(--accent);
		background: var(--accent-soft);
	}
	.swatch {
		width: 44px;
		height: 44px;
		border-radius: 12px;
		border: 1px solid var(--border);
		flex-shrink: 0;
	}
	.swatch-light {
		background: linear-gradient(135deg, #f7f4ec 45%, #dce6f5 45%);
	}
	.swatch-dark {
		background: linear-gradient(135deg, #141a26 45%, #2b3750 45%);
	}
	.theme-name {
		display: block;
		font-size: 14px;
		font-weight: 700;
	}
	.check {
		margin-left: auto;
		font-weight: 700;
		color: var(--accent);
	}
	.account {
		display: flex;
		align-items: center;
		gap: 12px;
		margin-top: 14px;
		padding: 14px;
		border-radius: 14px;
		background: var(--bg-surface-2);
		border: 1px solid var(--border);
	}
	.avatar {
		width: 44px;
		height: 44px;
		border-radius: 9999px;
		background: var(--accent);
		color: var(--accent-contrast);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 18px;
		font-weight: 700;
		flex-shrink: 0;
	}
	.account-copy {
		min-width: 0;
	}
	.account-name {
		font-size: 15px;
		font-weight: 700;
	}
	.actions {
		margin-top: 14px;
		display: flex;
		justify-content: flex-end;
	}
	.defaults {
		margin-top: 14px;
		display: flex;
		flex-direction: column;
		gap: 2px;
	}
	.default {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		padding: 11px 0;
		border-bottom: 1px solid var(--border);
		font-size: 13px;
	}
	.default:last-child {
		border-bottom: 0;
	}
	.default-label {
		font-weight: 600;
		color: var(--text-muted);
	}
	.default-value {
		font-weight: 700;
		color: var(--text);
		text-align: right;
	}
	@media (max-width: 640px) {
		.themes {
			grid-template-columns: 1fr;
		}
		.default {
			flex-direction: column;
			align-items: flex-start;
			gap: 2px;
		}
		.default-value {
			text-align: left;
		}
	}
</style>
