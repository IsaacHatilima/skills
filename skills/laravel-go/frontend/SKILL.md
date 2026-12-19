---
name: frontend
description: "Use when building Laravel Go Inertia React pages, typed props, links, forms, flash messages, pagination or shared frontend components."
---

# Laravel Go frontend

Applies to: `resources/js/`, `resources/css/`, `resources/views/`, browser routes in `routes/web.go` and Inertia responses in the Go app.

Pair with the project's `inertia-frontend` and read the installed `inertia.md`, `pagination.md` and `head.md`. For TypeScript follow `typescript/best-practices` when installed. Check the client versions and the page resolver in the app before deciding how to import or render a page.

## From Go to a page

`inertia.Render("Posts/Show", inertia.Props{"post": actions.GetPost(post)})` resolves to `resources/js/pages/Posts/Show.tsx` in the starter. Match case exactly. Use a PascalCase feature folder with `Index.tsx`, `Show.tsx`, `Create.tsx` and `Edit.tsx` as needed. Keep a page-specific type in the file. Move components, hooks and types used by sibling pages into the feature's `components/`, `hooks/` and `types/`, then into the shared `resources/js/` equivalents when another domain uses them.

For the projected post in `actions` the page only receives an ID and title.

```tsx
interface Props {
    post: { id: string; title: string };
}

export default function Show({ post }: Props) {
    return <h1>{post.title}</h1>;
}
```

- Mirror the action result's `json` tags and the keys in `inertia.Props`. Omit hidden fields. Model optionality accurately. A nullable relationship can be `editor?: User | null` when omission means unloaded. Use strings for UUIDs and for identifiers the server encodes as strings to preserve precision.
- Use `inertia.Middleware.Share` in `bootstrap/app.go` for genuinely global values. Keep resource data and permissions on the page. Check permission flags on the server again when the action is submitted.
- In the starter with `serverHead: true`, check the server head configuration for titles and metadata. Handle deferred props' initial absence. Keep the initial SSR and client renders consistent.

## Shared routes

Start with `routes/web.go`. Check the route name, method and path, including any group prefix, with `go run . route:list --json`.

Check the installed Laravel Go guides, Vite configuration and existing imports for Wayfinder or another client route helper. Recheck after framework upgrades. If the project already exposes the route through a helper, use its actual API and skip the manual definition. Import routes directly wherever needed. Keep ordinary route URLs out of Inertia page props, shared props and component props.

Without a helper, group reusable endpoints by resource in `resources/js/routes/`. For example, when `routes/web.go` registers `posts.store` as `POST /posts`, mirror that endpoint once in `resources/js/routes/posts.ts` and update it alongside any change to the Go route.

```ts
export const store = { method: 'post', url: '/posts' } as const;
```

Inertia's `Form` accepts this method and URL together. Other consumers can import the same export. For parameterized routes, export a function that takes the actual route key and encodes each path segment. Keep server-issued links such as signed downloads and pagination links intact.

## Forms on pages, in dialogs and in sheets

The form owns its submission. The parent owns where it opens and what happens after success. In `resources/js/pages/Posts/components/post-form.tsx`, the input name matches `CreatePost.Title`'s JSON tag.

```tsx
import { Form } from '@inertiajs/react';

import { store } from '@/routes/posts';

export function PostForm({ onCreated }: { onCreated?: () => void }) {
    return (
        <Form action={store} onSuccess={onCreated} resetOnSuccess>
            {({ errors, processing }) => (
                <>
                    <label htmlFor="title" className="block">Title</label>
                    <input
                        id="title"
                        name="title"
                        aria-invalid={!!errors.title}
                        aria-describedby={errors.title ? 'title-error' : undefined}
                    />
                    {errors.title && <p id="title-error">{errors.title}</p>}
                    <button type="submit" disabled={processing}>
                        {processing ? 'Creating post…' : 'Create post'}
                    </button>
                </>
            )}
        </Form>
    );
}
```

- **Dialog or sheet.** For a short form, open it from the current page and render `<PostForm onCreated={() => setOpen(false)} />` inside it. The existing page supplies any required choices. Opening it locally needs no `GET /posts/create`, `Create` handler or `Create.tsx`. Keep the overlay open with its values and field errors on failure. Close it in `onSuccess`, since `onFinish` also runs on errors. For an in-place create, have `Store` redirect back to the originating page so its data refreshes.
- **Dedicated page.** When the form is complex or needs its own URL, register `Create` and render `<PostForm />` in `Posts/Create.tsx`. It submits to the same `Store` endpoint. Apply the same distinction to `Edit` and `Update`.
- In either layout, focus the first invalid field after the errors render (see `frontend/form-design` when installed).

Use Inertia `Link` for internal navigation and `useForm` when the interaction requires programmatic control. Avoid submitting privileged hidden fields. On PATCH omit untouched fields and send null only for intentional clears. Let the server redirect back with field errors. After a successful write redirect to an existing page. For one-time messages call `inertia.Flash(r, "toast", message)` before redirecting, then narrow the value from `usePage().flash`. The starter's shared `status` comes from session flash separately.

Read paginated rows through `posts.data`. Follow the returned URLs with their validated filters, render disabled links when `url` is null and mark the active page. Render safe labels as text. Reset the page when changing filters.

Verify the Inertia props with a feature test, run the app's type, lint and build scripts, and exercise an invalid and a successful submission. With Tailwind v4 use the theme in `resources/css/app.css` and existing components.
