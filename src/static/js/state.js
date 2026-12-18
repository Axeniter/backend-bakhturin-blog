export const state = {
  user: null,
  query: {q: "", scope: "all", limit: 10, offset: 0},
};

export function canModify(post) {
  return Boolean(state.user) && (
    state.user.id === post.author_id ||
    (post.is_published && state.user.role === "admin")
  );
}
