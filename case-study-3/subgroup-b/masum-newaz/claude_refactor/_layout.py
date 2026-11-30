"""Shared helpers for the legacy session-layout modules.

Extracted from `v3_1_0_session_cookie_format` and
`v3_2_0_session_header_format`, which both carried their own copy of
this code (clone groups T2-6 and T3-1 in the clone report).

"""
from typing import Any, Callable, Dict, Hashable, Iterable, Tuple, Type, TYPE_CHECKING

if TYPE_CHECKING:
    from httpie.sessions import Session


def warn_outdated_layout(
    session: 'Session',
    *,
    warning_template: str,
    named_sessions_hint: str,
    more_info_link: str,
) -> None:
    """Warn that `session` uses an outdated layout and say how to upgrade it.

    The hint for upgrading all named sessions is only added for named
    (non-anonymous) sessions.

    """
    warning = warning_template.format(hostname=session.bound_host, session_id=session.session_id)
    if not session.is_anonymous:
        warning += named_sessions_hint
    warning += more_info_link
    session.warn_legacy_usage(warning)


def restore_original_layout(
    normalized_items: Iterable[Any],
    *,
    original_type: Type[Any],
    to_dict_entry: Callable[[Any], Tuple[Hashable, Any]],
) -> Any:
    """Convert normalized items back to the layout they were loaded from.

    If the session originally stored them as a dict, rebuild that dict from
    the `(key, value)` pair `to_dict_entry` returns for each item, with the
    last item winning on duplicate keys. Otherwise return the items unchanged.

    """
    if issubclass(original_type, dict):
        result: Dict[Hashable, Any] = {}
        for item in normalized_items:
            key, value = to_dict_entry(item)
            result[key] = value
        return result
    else:
        return normalized_items
