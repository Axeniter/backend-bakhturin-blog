const FIELD_LABELS = {
  title: "Заголовок",
  content: "Текст записи",
  text: "Текст комментария",
  username: "Логин",
  password: "Пароль",
  is_published: "Опубликовано",
};

export class ApiError extends Error {
  constructor(status, body) {
    super("HTTP " + status);
    this.status = status;
    this.body = body;
  }
}

function translateValidation(message) {
  if (!message) return "";
  if (message === "Text must not be blank") return "не может состоять только из пробелов";
  if (message.includes("Field must not be null")) return "не может быть пустым";
  if (message === "Field required") return "поле обязательно";
  let m = /^String should have at least (\d+) character/.exec(message);
  if (m)
    return m[1] === "1" ? "не может быть пустым" : "минимум символов: " + m[1];
  m = /^String should have at most (\d+) character/.exec(message);
  if (m) return "максимум символов: " + m[1];
  if (/valid boolean/.test(message)) return "ожидается да или нет";
  return "проверьте значение";
}

export function describeError(error, ctx) {
  if (!(error instanceof ApiError))
    return "Не удалось выполнить действие. Попробуйте ещё раз.";
  const { status, body } = error;
  switch (status) {
    case 0:
      return "Нет соединения. Проверьте интернет и попробуйте снова.";
    case 400: {
      const info = body?.detail || body || {};
      const label = FIELD_LABELS[info.field];
      const reason = translateValidation(info.error || (typeof info === "string" ? info : ""));
      return label
        ? "Поле «" + label + "» заполнено неверно: " + reason + "."
        : "Проверьте введённые данные.";
    }
    case 401:
      return ctx === "login"
        ? "Неверный логин или пароль."
        : "Нужно войти (или сессия истекла). Войдите и повторите действие.";
    case 403:
      return "У вас нет прав на это действие.";
    case 404:
      return "Запись недоступна или удалена.";
    case 409:
      if (ctx === "register") return "Такой логин уже занят.";
      if (ctx === "comment")
        return "Комментировать можно только опубликованные записи.";
      return "Не удалось сохранить изменения.";
    case 503:
      return "Не удалось добавить комментарий. Попробуйте немного позже.";
    case 429:
      return "Слишком много неудачных попыток входа. Подождите минуту.";
    default:
      return status >= 500
        ? "Ошибка сервера. Попробуйте позже."
        : "Не удалось выполнить действие.";
  }
}

