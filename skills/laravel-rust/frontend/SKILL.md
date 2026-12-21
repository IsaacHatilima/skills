---
name: frontend
description: "Use when adding or changing Inertia React pages in a Laravel Rust app: where a page lives, TypeScript types for its props, links and URLs, forms, pagination, select options, flash messages, or shared components in resources/js."
---

# Frontend

Applies to: `resources/js/**` and `resources/css/**`.

Use the referenced `frontend/` design skills when installed.

This builds on the official `inertia-frontend` skill, which covers Tailwind v4, `<Link>`, `<Form>`, deferred props, SSR and the verification commands. Read `inertia.md` and "Rendering links with Inertia" in `pagination.md` in the installed docs. For client-side APIs, read the Inertia v3 docs, whose server examples are PHP.

## Where pages live

- Match the handler's Inertia name to the PascalCase path under `resources/js/pages/`. Group related auth flows in `Auth/`, for example `Auth/Login/Create.tsx`, `Auth/Register/Create.tsx` and `Auth/Profile/Edit.tsx`. A standalone resource such as `Blog/Index` renders `resources/js/pages/Blog/Index.tsx`.
- Keep feature-specific components, hooks and types beside the pages that use them. Examples include `Auth/Profile/components/AppearanceSettings.tsx` and `Blog/types/blog.ts`. Follow existing file naming in each app.
- Once a second feature uses a component or hook, it moves to `resources/js/components/` or `resources/js/hooks/`, and a shared type moves to `resources/js/types/`.
- Reuse what the skeleton already has: the UI primitives in `resources/js/components/ui/`, the hooks in `resources/js/hooks/`, and `cn` in `resources/js/lib/utils.ts`. Layouts go in `resources/js/layouts/`.
- A page default-exports its component and declares `interface Props`. Other components are named exports, in kebab-case files (`pagination.tsx`), and hooks live in `use-*.ts` files, as the skeleton names them.
- The page title comes from the server: the handler calls `head::merge(Head::new().title(..))`, and the skeleton's `serverHead: true` applies it (see `head.md`).

## Types mirror what Rust serializes

Write each page's types from the Rust values the handler passes, field for field:

| Rust | TypeScript |
|---|---|
| A field name | The same snake_case name, unless the struct has `#[serde(rename_all = ..)]` |
| `u64`, `i64`, `i32` | `number` |
| `String`, `Timestamp` (RFC 3339 text) and `Decimal` (text, such as `"149.90"`) | `string` |
| `Option<T>` | `T \| null` |
| A value enum | A union of its serde names: `'newest' \| 'oldest'` |
| A relation, such as `#[belongs_to] user` | An optional field, `user?: User`, because an unloaded relation is left out |
| `with_count` | An optional count, `blogs_count?: number` |
| `#[serde(skip)]` | Nothing. Never declare it |
| `Paginator<T>` | `Paginator<T>`, read through `blogs.data` |

- Prop names are exactly the keys in `props! { .. }`: `props! { blogs, sorts }` gives `blogs` and `sorts`.
- Change the TypeScript type in the same change as the Rust struct or action result. `npm run types:check` can't see the Rust side, so feature tests assert the props (see `tests`).

The `Blog` resource in `handlers` and `models` uses these types.

```ts
// resources/js/pages/Blog/types/blog.ts
export interface Blog {
    id: number;
    user_id: number;
    title: string;
    created_at: string;
    updated_at: string;
}

export interface PaginatorLink {
    url: string | null;
    label: string;
    page: number | null;
    active: boolean;
}

export interface Paginator<T> {
    data: T[];
    current_page: number;
    last_page: number;
    per_page: number;
    total: number;
    from: number | null;
    to: number | null;
    links: PaginatorLink[];
}
```

## Links and URLs

- Laravel Rust has no Wayfinder and no client-side route helper. Link with `<Link>` from `@inertiajs/react`, writing a resource path the way `resource!` serves it: `/blog`, `` `/blog/${blog.id}` ``. Check the route definition for explicit paths and prefixes. A domain folder like `auth` does not add a URL segment (see `handlers`).
- Pass any URL the server has to build as a prop: signed URLs, `storage::temporary_url(..)`, and routes whose paths aren't plain resource paths, built with `route!(..)?` in the handler.
- A link that changes data uses a method and renders a button: `<Link href={..} method="delete" as="button">`.
- Query parameters go in `data`: `<Link href="/blog" data={{ sort: 'oldest' }} preserveState>`. The query struct drops values it doesn't recognise (see `validation`).

## Forms

- Use Inertia's `<Form action={..} method="patch">`, as `inertia-frontend` prefers. Each input's `name` is the input struct's field name (`title`, `published_at`), and its error is `errors.title`. Render each error directly under its own input, with `id="<field>-error"`, and link it from the input with `aria-describedby` and `aria-invalid` while the error is present, so screen readers announce it with the field. Never collect a field's error under another input.
- Use `processing` to disable the submit button and show progress inside it (see `frontend/button-design`).
- Validation runs on the server. A failed submission redirects back, and `<Form>` shows the errors and keeps the input. Focus the first invalid field once the errors render (see `frontend/form-design`). Omit `required` unless explicitly requested (see `frontend/input-design`).
- Render enum choices from the options prop (`sorts.map((sort) => ..)` with `sort.value` and `sort.label`). Never hard-code the values or their wording (see `models`).
- For JSON lookups without a page visit, such as search as you type, use `useHttp` from the installed `@inertiajs/react` against a JSON route. Debounce it. Cancelling an in-flight request rejects its promise, so treat a cancellation as expected and report only other failures.

## Login and register pages

The handlers render `Auth/Login/Create` and `Auth/Register/Create`. These forms post to `/login` and `/register`. Each field name matches the corresponding validation type, including `first_name` and `last_name` on `Registration`.

```tsx
// resources/js/pages/Auth/Login/Create.tsx
import { Form, Link } from '@inertiajs/react';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

export default function Create() {
    return (
        <main className="mx-auto max-w-sm p-6">
            <h1 className="text-2xl font-semibold">Log in</h1>
            <Form action="/login" method="post" resetOnError={['password']} className="mt-6 space-y-4">
                {({ errors, processing }) => (
                    <>
                        <div className="space-y-1">
                            <Label htmlFor="email">Email</Label>
                            <Input
                                id="email"
                                name="email"
                                type="email"
                                autoComplete="email"
                                autoFocus
                                aria-invalid={!!errors.email}
                                aria-describedby={errors.email ? 'email-error' : undefined}
                            />
                            {errors.email && (
                                <p id="email-error" className="text-sm text-red-600">
                                    {errors.email}
                                </p>
                            )}
                        </div>
                        <div className="space-y-1">
                            <Label htmlFor="password">Password</Label>
                            <Input
                                id="password"
                                name="password"
                                type="password"
                                autoComplete="current-password"
                                aria-invalid={!!errors.password}
                                aria-describedby={errors.password ? 'password-error' : undefined}
                            />
                            {errors.password && (
                                <p id="password-error" className="text-sm text-red-600">
                                    {errors.password}
                                </p>
                            )}
                        </div>
                        <div className="flex items-center gap-2">
                            <input id="remember" name="remember" type="checkbox" className="size-4" />
                            <Label htmlFor="remember">Remember me</Label>
                        </div>
                        <Button type="submit" disabled={processing} className="w-full">
                            {processing ? 'Logging in…' : 'Log in'}
                        </Button>
                    </>
                )}
            </Form>
            <p className="mt-4 text-sm">
                No account? <Link href="/register">Register</Link>
            </p>
        </main>
    );
}
```

- "Remember me" is a native checkbox. It sends `on`, which the server reads as `true`, and a browser leaves it out when it's unchecked, so `remember` defaults to `false`.
- `resetOnError` clears the password fields after a failed attempt, and keeps the email.
- `Auth/Register/Create.tsx` follows the same pattern, posting to `/register`. Both password inputs use `autoComplete="new-password"`, and the confirmation shows its own mismatch error (see `validation`):

```tsx
// resources/js/pages/Auth/Register/Create.tsx
import { Form, Link } from '@inertiajs/react';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

export default function Create() {
    return (
        <main className="mx-auto max-w-sm p-6">
            <h1 className="text-2xl font-semibold">Register</h1>
            <Form
                action="/register"
                method="post"
                resetOnError={['password', 'password_confirmation']}
                className="mt-6 space-y-4"
            >
                {({ errors, processing }) => (
                    <>
                        <div className="space-y-1">
                            <Label htmlFor="first_name">First name</Label>
                            <Input
                                id="first_name"
                                name="first_name"
                                autoComplete="given-name"
                                autoFocus
                                aria-invalid={!!errors.first_name}
                                aria-describedby={errors.first_name ? 'first_name-error' : undefined}
                            />
                            {errors.first_name && (
                                <p id="first_name-error" className="text-sm text-red-600">
                                    {errors.first_name}
                                </p>
                            )}
                        </div>
                        <div className="space-y-1">
                            <Label htmlFor="last_name">Last name</Label>
                            <Input
                                id="last_name"
                                name="last_name"
                                autoComplete="family-name"
                                aria-invalid={!!errors.last_name}
                                aria-describedby={errors.last_name ? 'last_name-error' : undefined}
                            />
                            {errors.last_name && (
                                <p id="last_name-error" className="text-sm text-red-600">
                                    {errors.last_name}
                                </p>
                            )}
                        </div>
                        <div className="space-y-1">
                            <Label htmlFor="email">Email</Label>
                            <Input
                                id="email"
                                name="email"
                                type="email"
                                autoComplete="email"
                                aria-invalid={!!errors.email}
                                aria-describedby={errors.email ? 'email-error' : undefined}
                            />
                            {errors.email && (
                                <p id="email-error" className="text-sm text-red-600">
                                    {errors.email}
                                </p>
                            )}
                        </div>
                        <div className="space-y-1">
                            <Label htmlFor="password">Password</Label>
                            <Input
                                id="password"
                                name="password"
                                type="password"
                                autoComplete="new-password"
                                aria-invalid={!!errors.password}
                                aria-describedby={errors.password ? 'password-error' : undefined}
                            />
                            {errors.password && (
                                <p id="password-error" className="text-sm text-red-600">
                                    {errors.password}
                                </p>
                            )}
                        </div>
                        <div className="space-y-1">
                            <Label htmlFor="password_confirmation">Confirm password</Label>
                            <Input
                                id="password_confirmation"
                                name="password_confirmation"
                                type="password"
                                autoComplete="new-password"
                                aria-invalid={!!errors.password_confirmation}
                                aria-describedby={
                                    errors.password_confirmation ? 'password_confirmation-error' : undefined
                                }
                            />
                            {errors.password_confirmation && (
                                <p id="password_confirmation-error" className="text-sm text-red-600">
                                    {errors.password_confirmation}
                                </p>
                            )}
                        </div>
                        <Button type="submit" disabled={processing} className="w-full">
                            {processing ? 'Registering…' : 'Register'}
                        </Button>
                    </>
                )}
            </Form>
            <p className="mt-4 text-sm">
                Already registered? <Link href="/login">Log in</Link>
            </p>
        </main>
    );
}
```

- Logging out is a button that sends `DELETE`, not a link a crawler could follow. Put it where people look for it: top right, at the page's normal text contrast, never as a muted footer link.

Share only what the navigation needs. In the example app, the session provider has already loaded `user.profile`. The middleware derives a display name without sending the entire user or profile. Keep the address on the profile page and credentials out of all props (see `models` and `tests`).

```rust
// src/http/middleware/handle_inertia_requests.rs, inside impl inertia::Middleware
async fn share(&self, request: &Request) -> laravel::Result<Props> {
    let user = request.user::<User>().await?.map(|user| {
        serde_json::json!({
            "name": format!("{} {}", user.profile.first_name, user.profile.last_name),
            "email": user.email,
            "avatarUrl": null,
            "two_factor_enabled": user.two_factor_secret.is_some(),
        })
    });
    Ok(props! {
        name => laravel::config().app.name.clone(),
        user,
        status => request.session().ok().and_then(|session| session.get::<String>("status")),
    })
}
```

The shared type lives in `resources/js/types/` and the navigation in `resources/js/components/`.

```ts
// resources/js/types/user.ts
export interface User {
    name: string;
    email: string;
    avatarUrl: string | null;
    two_factor_enabled: boolean;
}
```

```tsx
// resources/js/components/auth-nav.tsx
import { Form, Link, usePage } from '@inertiajs/react';

import type { User } from '@/types/user';

interface SharedProps {
    user: User | null;
    [key: string]: unknown;
}

export function AuthNav() {
    const { user } = usePage<SharedProps>().props;

    return (
        <nav className="absolute top-0 right-0 z-10 flex items-center gap-4 p-6 text-sm font-medium text-foreground">
            {user ? (
                <>
                    <span>{user.name}</span>
                    <Form action="/logout" method="delete">
                        {({ processing }) => (
                            <button type="submit" disabled={processing} className="underline underline-offset-4">
                                {processing ? 'Logging out…' : 'Log out'}
                            </button>
                        )}
                    </Form>
                </>
            ) : (
                <>
                    <Link href="/login">Log in</Link>
                    <Link href="/register">Register</Link>
                </>
            )}
        </nav>
    );
}
```

Render `<AuthNav />` first inside the page's outer container, which must be `relative`, as the skeleton's `Welcome.tsx` is. Once the app has a layout in `resources/js/layouts/`, the nav moves into the layout's header.

## Flash messages

- Follow the project's delivery path. With `redirect!(edit).with("status", "Profile saved.")`, the Inertia middleware above shares `status`. The auth layout can show it in a form alert and the dashboard layout can show it through Sonner. Choose one reader for each page.
- In apps using `inertia::flash("toast", value)?` before the redirect, read `usePage().flash`. Avoid also sending the same message as a `status` prop.
- Flash in the shape the project's flash reader expects:
  - The skeleton's `Toaster` (`components/ui/sonner.tsx`, through `hooks/use-flash-toast.ts`) reads `flash.toast` as `{ type: 'success' | 'info' | 'warning' | 'error', message: string }`. Nothing mounts it by default.
  - The official `inertia-frontend` example flashes a plain string and checks `typeof toast === 'string'`.
- Show one success toast after a user-initiated change. Keep validation errors inline and background updates quiet (see `frontend/notifications`).

## Pagination and select options

These snippets implement `Index.tsx` with the `BlogSort` options from `models` and the paginator's links. The paginator builds its own link labels, which include HTML entities such as `&laquo;`, so they're rendered as HTML (see `security`). Its links keep `?sort=` because the action returns `paginator.appends(filters)` (see `actions`). Two gap entries can share the label `...`, so the links are keyed by index; the server orders them and they're never reordered:

```ts
// resources/js/pages/Blog/types/blog.ts, after the paginator types
export type BlogSort = 'newest' | 'oldest';
```

```tsx
// resources/js/pages/Blog/components/pagination.tsx
import { Link } from '@inertiajs/react';

import type { PaginatorLink } from '../types/blog';

interface Props {
    links: PaginatorLink[];
}

export function Pagination({ links }: Props) {
    return (
        <nav className="mt-6 flex gap-2">
            {links.map((link, index) =>
                link.url ? (
                    <Link
                        key={index}
                        href={link.url}
                        preserveScroll
                        className={link.active ? 'font-semibold' : ''}
                        dangerouslySetInnerHTML={{ __html: link.label }}
                    />
                ) : (
                    <span key={index} dangerouslySetInnerHTML={{ __html: link.label }} />
                ),
            )}
        </nav>
    );
}
```

```tsx
// resources/js/pages/Blog/Index.tsx
import { Link } from '@inertiajs/react';

import { Pagination } from './components/pagination';
import type { Blog, BlogSort, Paginator } from './types/blog';

interface Props {
    blogs: Paginator<Blog>;
    sorts: { value: BlogSort; label: string }[];
}

export default function Index({ blogs, sorts }: Props) {
    return (
        <main className="mx-auto max-w-3xl p-6">
            <h1 className="text-2xl font-semibold">Blogs</h1>
            <nav className="mt-4 flex gap-3">
                {sorts.map((sort) => (
                    <Link key={sort.value} href="/blog" data={{ sort: sort.value }} preserveState>
                        {sort.label}
                    </Link>
                ))}
            </nav>
            <ul className="mt-4 space-y-2">
                {blogs.data.map((blog) => (
                    <li key={blog.id}>
                        <Link href={`/blog/${blog.id}`}>{blog.title}</Link>
                    </li>
                ))}
            </ul>
            <Pagination links={blogs.links} />
        </main>
    );
}
```

## Verify

- Run `npm run types:check`, `npm run check` and `npm run build`, as `inertia-frontend` lists them.
- Feature tests assert each page's component and props (see `tests`). `.component("Blog/Index")` also fails when the page file is missing.
- Run the project’s browser tests when available. Check the visible flow and report any unverified states.
