"""
Module demonstrating function and method overloading with typing.overload
"""

from typing import Any, overload


# Example of function overloading
@overload
def process_data(data: str) -> dict[str, str]: ...


@overload
def process_data(data: int) -> dict[str, int]: ...


@overload
def process_data(data: list[str | int]) -> dict[str, list[str | int]]: ...


def process_data(data: str | int | list[str | int]) -> dict[str, Any]:
***REMOVED***
    Process data based on its type.

    - If string: returns a dict with 'value': <string>
    - If int: returns a dict with 'value': <int>
    - If list: returns a dict with 'value': <list>
***REMOVED***
    return {"value": data}


# Class with overloaded methods
class DataProcessor:
***REMOVED***
    A class demonstrating method overloading.
***REMOVED***

    @overload
    def transform(self, input_value: str) -> str: ...

    @overload
    def transform(self, input_value: int) -> int: ...

    @overload
    def transform(self, input_value: list[Any]) -> list[Any]: ...

    def transform(self, input_value: str | int | list[Any]) -> str | int | list[Any]:
    ***REMOVED***
        Transform input based on its type.

        - If string: returns the string in uppercase
        - If int: returns the int multiplied by 2
        - If list: returns the list sorted
    ***REMOVED***
        if isinstance(input_value, str):
            return input_value.upper()
        elif isinstance(input_value, int):
            return input_value * 2
        elif isinstance(input_value, list):
    ***REMOVED***
                return sorted(input_value)
            except TypeError:
                return input_value
        return input_value

    @overload
    def fetch(self, id: int) -> dict[str, Any]: ...

    @overload
    def fetch(self, id: str, cache: bool = False) -> dict[str, Any] | None: ...

    def fetch(self, id: int | str, cache: bool = False) -> dict[str, Any] | None:
    ***REMOVED***
        Fetch data for a given ID.

    ***REMOVED***
            id: The ID to fetch, either numeric or string
            cache: Whether to use cache for string IDs

***REMOVED***
            Data dictionary or None if not found

    ***REMOVED***
        # Implementation would actually fetch data
        if isinstance(id, int):
            return {"id": id, "type": "numeric"}
        else:
            return {"id": id, "type": "string", "cached": cache}
