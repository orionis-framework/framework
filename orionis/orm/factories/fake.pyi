# Provider signatures are checked by tests/orm/factories/test_fake.py.
# Signatures derived from Faker 40.83.0 proxy.pyi.
# Parameter names remain native to each provider.
# Dynamic custom providers remain accessible through __getattr__.
# Preserve upstream parameter names and provider type annotations.
# Upstream provider prose retains Faker's MIT license; see LICENCE.
# ruff: noqa: A002, ANN401, ICN001, PYI021, PYI041, PYI051

"""Describe locale-aware data providers and their unique and optional views."""

from collections import OrderedDict
from collections.abc import Callable
from collections.abc import Collection
from collections.abc import Iterable
from collections.abc import Iterator
from collections.abc import Sequence
from decimal import Decimal
from faker.providers import T
from faker.providers.python import TEnum
from faker.typing import CardType
from json import encoder
from random import Random
from typing import Any
from typing import Literal
from typing import overload
from uuid import UUID
import datetime

class _ProviderMethods:
    """Expose localized Faker providers through camelCase methods."""

    def address(self) -> str:
        """Generate a localized postal address.

        Returns
        -------
        str
            Postal address formatted for the selected locale.

        Notes
        -----
        Faker formatter: ``address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def administrativeUnit(self) -> str:
        """Generate a localized administrative unit name.

        Returns
        -------
        str
            Local administrative division name.

        Notes
        -----
        Faker formatter: ``administrative_unit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bothify(self, text: str = ..., letters: str = ...) -> str:
        """Replace numeric and alphabetic placeholders with random characters.

        Number signs produce digits, percent signs produce nonzero digits and
        dollar signs produce digits from two to nine. Exclamation marks and at
        signs permit empty replacements.
        Question marks draw characters from the supplied letters.

        Parameters
        ----------
        text : str, optional
            Pattern containing placeholders to replace.
        letters : str, optional
            Character population used for alphabetic placeholders.

        Returns
        -------
        str
            Text with numeric and alphabetic placeholders expanded.

        Notes
        -----
        Faker formatter: ``bothify``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingNumber(self) -> str:
        """Generate a building number.

        Returns
        -------
        str
            Street number in the local address format.

        Notes
        -----
        Faker formatter: ``building_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def city(self) -> str:
        """Generate a city.

        Returns
        -------
        str
            City name drawn from the active locale.

        Notes
        -----
        Faker formatter: ``city``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityPrefix(self) -> str:
        """Generate a city prefix.

        Returns
        -------
        str
            City prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``city_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def citySuffix(self) -> str:
        """Generate a city suffix.

        Returns
        -------
        str
            City suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``city_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def country(self) -> str:
        """Generate a country.

        Returns
        -------
        str
            Country name in the selected language.

        Notes
        -----
        Faker formatter: ``country``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def countryCode(self, representation: str = ...) -> str:
        """Generate a country code.

        Parameters
        ----------
        representation : str, optional
            Country-code representation, such as alpha-2 or alpha-3.

        Returns
        -------
        str
            Country identifier in the requested representation.

        Notes
        -----
        Faker formatter: ``country_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currentCountry(self) -> str:
        """Return the country associated with the selected locale.

        Returns
        -------
        str
            Country name associated with the selected locale.

        Notes
        -----
        Faker formatter: ``current_country``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currentCountryCode(self) -> str:
        """Return the country code associated with the selected locale.

        Returns
        -------
        str
            Country code associated with the selected locale.

        Notes
        -----
        Faker formatter: ``current_country_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def hexify(self, text: str = ..., upper: bool = ...) -> str:
        """Replace hexadecimal placeholders with random digits.

        Parameters
        ----------
        text : str, optional
            Pattern containing placeholders to replace.
        upper : bool, optional
            Use uppercase letters for hexadecimal digits.

        Returns
        -------
        str
            Text with each hexadecimal placeholder expanded.

        Notes
        -----
        Faker formatter: ``hexify``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def languageCode(self) -> str:
        """Generate a language code.

        Returns
        -------
        str
            Language identifier selected from the available codes.

        Notes
        -----
        Faker formatter: ``language_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lexify(self, text: str = ..., letters: str = ...) -> str:
        """Fill question marks with characters from a letter set.

        Parameters
        ----------
        text : str, optional
            Pattern containing placeholders to replace.
        letters : str, optional
            Character population used for alphabetic placeholders.

        Returns
        -------
        str
            Text with question marks replaced by selected letters.

        Notes
        -----
        Faker formatter: ``lexify``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def locale(self) -> str:
        """Select a locale identifier.

        Returns
        -------
        str
            Locale identifier consisting of language and territory codes.

        Notes
        -----
        Faker formatter: ``locale``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def militaryApo(self) -> str:
        """Generate a military APO address.

        Returns
        -------
        str
            Military APO address for the configured locale.

        Notes
        -----
        Faker formatter: ``military_apo``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def militaryDpo(self) -> str:
        """Generate a military DPO address.

        Returns
        -------
        str
            Military DPO address for the configured locale.

        Notes
        -----
        Faker formatter: ``military_dpo``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def militaryShip(self) -> str:
        """Generate a military ship.

        Returns
        -------
        str
            Military ship for the configured locale.

        Notes
        -----
        Faker formatter: ``military_ship``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def militaryState(self) -> str:
        """Generate a military state.

        Returns
        -------
        str
            Military state for the configured locale.

        Notes
        -----
        Faker formatter: ``military_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def numerify(self, text: str = ...) -> str:
        """Replace numeric placeholders with random digits.

        Number signs produce digits, percent signs produce nonzero digits and
        dollar signs produce digits from two to nine. Exclamation marks and at
        signs permit empty replacements.

        Parameters
        ----------
        text : str, optional
            Pattern containing placeholders to replace.

        Returns
        -------
        str
            Text with the numeric placeholders expanded.

        Notes
        -----
        Faker formatter: ``numerify``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalcode(self) -> str:
        """Generate a postal code.

        Returns
        -------
        str
            Postal code matching the local address format.

        Notes
        -----
        Faker formatter: ``postalcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalcodeInState(self, state_abbr: str | None = ...) -> str:
        """Select a postal code within the requested state.

        Parameters
        ----------
        state_abbr : str or None, optional
            State abbreviation used to select localized address data.

        Returns
        -------
        str
            Postal code assigned to the requested state.

        Notes
        -----
        Faker formatter: ``postalcode_in_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalcodePlus4(self) -> str:
        """Generate a postal code with a four-digit extension.

        Returns
        -------
        str
            Postal code with a four-digit delivery extension.

        Notes
        -----
        Faker formatter: ``postalcode_plus4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcode(self) -> str:
        """Generate a postal code.

        Returns
        -------
        str
            Postal code matching the local address format.

        Notes
        -----
        Faker formatter: ``postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcodeInState(self, state_abbr: str | None = ...) -> str:
        """Select a postal code within the requested state.

        Parameters
        ----------
        state_abbr : str or None, optional
            A state abbreviation.

        Returns
        -------
        str
            Postal code assigned to the requested state.

        Notes
        -----
        Faker formatter: ``postcode_in_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomChoices(
        self,
        elements: Collection[T] | OrderedDict[T, float],
        length: int | None = ...,
    ) -> Sequence[T]:
        """Select random elements with replacement from a population.

        Parameters
        ----------
        elements : Collection[T] or OrderedDict[T, float]
            Population to sample with optional OrderedDict weights.
        length : int or None, optional
            Number of elements to draw from the population.

        Returns
        -------
        Sequence[T]
            Sampled elements in draw order, including possible repeats.

        Notes
        -----
        Faker formatter: ``random_choices``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomChoices(self, *, length: int | None = ...) -> Sequence[str]:
        """Select random elements with replacement from a population.

        Parameters
        ----------
        length : int or None, optional
            Number of elements to draw from the population.

        Returns
        -------
        Sequence[str]
            Sampled elements in draw order, including possible repeats.

        Notes
        -----
        Use Faker's default string population when elements is omitted.
        Faker formatter: ``random_choices``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomDigit(self) -> int:
        """Generate a digit.

        Returns
        -------
        int
            One digit from zero through nine.

        Notes
        -----
        Faker formatter: ``random_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomDigitAboveTwo(self) -> int:
        """Select a digit between two and nine.

        Returns
        -------
        int
            One digit from two through nine.

        Notes
        -----
        Faker formatter: ``random_digit_above_two``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomDigitNotNull(self) -> int:
        """Select a nonzero digit.

        Returns
        -------
        int
            One digit from one through nine.

        Notes
        -----
        Faker formatter: ``random_digit_not_null``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomDigitNotNullOrEmpty(self) -> int | str:
        """Select a nonzero digit or an empty string.

        Returns
        -------
        int or str
            A nonzero digit or the empty string.

        Notes
        -----
        Faker formatter: ``random_digit_not_null_or_empty``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomDigitOrEmpty(self) -> int | str:
        """Select a digit or an empty string.

        Returns
        -------
        int or str
            A digit from zero through nine or the empty string.

        Notes
        -----
        Faker formatter: ``random_digit_or_empty``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomElement(self, elements: Collection[T] | OrderedDict[T, float]) -> T:
        """Select one random element from a population.

        Parameters
        ----------
        elements : Collection[T] or OrderedDict[T, float]
            Population to sample with optional OrderedDict weights.

        Returns
        -------
        T
            One element drawn from the selected population.

        Notes
        -----
        Faker formatter: ``random_element``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomElement(self) -> str:
        """Select one random element from a population.

        Returns
        -------
        str
            One element drawn from the selected population.

        Notes
        -----
        Use Faker's default string population when elements is omitted.
        Faker formatter: ``random_element``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomElements(
        self,
        elements: Collection[T] | OrderedDict[T, float],
        length: int | None = ...,
        unique: bool = ...,
        use_weighting: bool | None = ...,
    ) -> Sequence[T]:
        """Select random elements with optional uniqueness and weights.

        Parameters
        ----------
        elements : Collection[T] or OrderedDict[T, float]
            Population to sample with optional OrderedDict weights.
        length : int or None, optional
            Number of elements to draw from the population.
        unique : bool, optional
            Require distinct elements within the generated sample.
        use_weighting : bool or None, optional
            Apply element weights when supported by the provider.

        Returns
        -------
        Sequence[T]
            Elements drawn according to the requested size and uniqueness policy.

        Notes
        -----
        Faker formatter: ``random_elements``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomElements(
        self,
        *,
        length: int | None = ...,
        unique: bool = ...,
        use_weighting: bool | None = ...,
    ) -> Sequence[str]:
        """Select random elements with optional uniqueness and weights.

        Parameters
        ----------
        length : int or None, optional
            Number of elements to draw from the population.
        unique : bool, optional
            Require distinct elements within the generated sample.
        use_weighting : bool or None, optional
            Apply element weights when supported by the provider.

        Returns
        -------
        Sequence[str]
            Elements drawn according to the requested size and uniqueness policy.

        Notes
        -----
        Use Faker's default string population when elements is omitted.
        Faker formatter: ``random_elements``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomInt(self, min: int = ..., max: int = ..., step: int = ...) -> int:
        """Generate an integer between inclusive bounds using a step.

        Parameters
        ----------
        min : int, optional
            Inclusive lower bound for the generated value.
        max : int, optional
            Inclusive upper bound for the generated value.
        step : int, optional
            Distance between eligible integers within the requested interval.

        Returns
        -------
        int
            A value sampled from ``range(min, max + 1, step)``.

        Notes
        -----
        Faker formatter: ``random_int``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomLetter(self) -> str:
        """Choose an ASCII letter.

        Returns
        -------
        str
            One uppercase or lowercase ASCII letter.

        Notes
        -----
        Faker formatter: ``random_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomLetters(self, length: int = ...) -> Sequence[str]:
        """Generate random letters.

        Parameters
        ----------
        length : int, optional
            Number of letters to select.

        Returns
        -------
        Sequence[str]
            Sequence of randomly selected letters.

        Notes
        -----
        Faker formatter: ``random_letters``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomLowercaseLetter(self) -> str:
        """Generate a random lowercase letter.

        Returns
        -------
        str
            One lowercase ASCII letter.

        Notes
        -----
        Faker formatter: ``random_lowercase_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomNumber(self, digits: int | None = ..., fix_len: bool = ...) -> int:
        """Generate an integer with the requested number of digits.

        Parameters
        ----------
        digits : int or None, optional
            Number of digits in the generated integer.
        fix_len : bool, optional
            Require the generated integer to contain exactly digits digits.

        Returns
        -------
        int
            Integer constrained by the requested number of digits.

        Notes
        -----
        Faker formatter: ``random_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomSample(
        self,
        elements: Collection[T] | OrderedDict[T, float],
        length: int | None = ...,
    ) -> Sequence[T]:
        """Select random elements without replacement from a population.

        Parameters
        ----------
        elements : Collection[T] or OrderedDict[T, float]
            Population to sample with optional OrderedDict weights.
        length : int or None, optional
            Number of elements to draw from the population.

        Returns
        -------
        Sequence[T]
            Sampled elements without replacement.

        Notes
        -----
        Faker formatter: ``random_sample``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomSample(self, *, length: int | None = ...) -> Sequence[str]:
        """Select random elements without replacement from a population.

        Parameters
        ----------
        length : int or None, optional
            Number of elements to draw from the population.

        Returns
        -------
        Sequence[str]
            Sampled elements without replacement.

        Notes
        -----
        Use Faker's default string population when elements is omitted.
        Faker formatter: ``random_sample``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomUppercaseLetter(self) -> str:
        """Generate a random uppercase letter.

        Returns
        -------
        str
            One uppercase ASCII letter.

        Notes
        -----
        Faker formatter: ``random_uppercase_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomizeNbElements(
        self,
        number: int = ...,
        le: bool = ...,
        ge: bool = ...,
        min: int | None = ...,
        max: int | None = ...,
    ) -> int:
        """Vary a target count within the selected limits.

        Parameters
        ----------
        number : int, optional
            Target count around which to vary the result.
        le : bool, optional
            Cap the randomized count at the target.
        ge : bool, optional
            Keep the randomized count at or above the target.
        min : int or None, optional
            Inclusive lower bound for the generated value.
        max : int or None, optional
            Inclusive upper bound for the generated value.

        Returns
        -------
        int
            Count near the target within the requested bounds.

        Notes
        -----
        Faker formatter: ``randomize_nb_elements``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def secondaryAddress(self) -> str:
        """Generate a secondary address.

        Returns
        -------
        str
            Secondary address for the configured locale.

        Notes
        -----
        Faker formatter: ``secondary_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def state(self) -> str:
        """Generate a state.

        Returns
        -------
        str
            State for the configured locale.

        Notes
        -----
        Faker formatter: ``state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def stateAbbr(
        self,
        include_territories: bool = ...,
        include_freely_associated_states: bool = ...,
    ) -> str:
        """Select a state or territory abbreviation.

        Parameters
        ----------
        include_territories : bool, optional
            If True, territories will be included. If False, US territories will be
            excluded.
        include_freely_associated_states : bool, optional
            If True, freely-associated states will be included. If False, sovereign
            states in free association with the US will be excluded.

        Returns
        -------
        str
            Abbreviation of a state or eligible territory.

        Notes
        -----
        Faker formatter: ``state_abbr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetAddress(self) -> str:
        """Generate a street address.

        Returns
        -------
        str
            Street name and building number in local address order.

        Notes
        -----
        Faker formatter: ``street_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetName(self) -> str:
        """Generate a street name.

        Returns
        -------
        str
            Street name for the configured locale.

        Notes
        -----
        Faker formatter: ``street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetSuffix(self) -> str:
        """Generate a street suffix.

        Returns
        -------
        str
            Street suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zipcode(self) -> str:
        """Generate a sample ZIP code.

        Returns
        -------
        str
            ZIP code formatted for the selected region.

        Notes
        -----
        Faker formatter: ``zipcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zipcodeInState(self, state_abbr: str | None = ...) -> str:
        """Select a ZIP code within the requested state.

        Parameters
        ----------
        state_abbr : str or None, optional
            State abbreviation used to select localized address data.

        Returns
        -------
        str
            Postal code assigned to the requested state.

        Notes
        -----
        Faker formatter: ``zipcode_in_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zipcodePlus4(self) -> str:
        """Generate a ZIP code with a four-digit extension.

        Returns
        -------
        str
            ZIP code with a four-digit delivery extension.

        Notes
        -----
        Faker formatter: ``zipcode_plus4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlate(self) -> str:
        """Generate a license plate.

        Returns
        -------
        str
            License plate for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vin(self) -> str:
        """Generate a vehicle identification number.

        Returns
        -------
        str
            Vehicle identification number.

        Notes
        -----
        Faker formatter: ``vin``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def aba(self) -> str:
        """Generate an ABA routing number.

        Returns
        -------
        str
            Bank routing number in ABA format.

        Notes
        -----
        Faker formatter: ``aba``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bank(self) -> str:
        """Generate a bank name.

        Returns
        -------
        str
            Bank name for the configured locale.

        Notes
        -----
        Faker formatter: ``bank``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bankCountry(self) -> str:
        """Generate a country associated with a bank.

        Returns
        -------
        str
            Country associated with the localized bank data.

        Notes
        -----
        Faker formatter: ``bank_country``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bban(self) -> str:
        """Generate a national bank account number.

        Returns
        -------
        str
            Account identifier in the national banking format.

        Notes
        -----
        Faker formatter: ``bban``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def iban(self) -> str:
        """Generate an international bank account number.

        Returns
        -------
        str
            Bank account number formatted with a country code and check digits.

        Notes
        -----
        Faker formatter: ``iban``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def swift(
        self,
        length: int | None = ...,
        primary: bool = ...,
        use_dataset: bool = ...,
    ) -> str:
        """Generate a SWIFT bank code.

        Parameters
        ----------
        length : int or None, optional
            Number of characters in the SWIFT code.
        primary : bool, optional
            Use the primary office code for the branch segment.
        use_dataset : bool, optional
            Select a code from the available SWIFT dataset.

        Returns
        -------
        str
            SWIFT bank identifier with the selected length and branch policy.

        Notes
        -----
        Faker formatter: ``swift``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def swift11(self, primary: bool = ..., use_dataset: bool = ...) -> str:
        """Generate an eleven-character SWIFT code.

        Parameters
        ----------
        primary : bool, optional
            Use the primary office code for the branch segment.
        use_dataset : bool, optional
            Select a code from the available SWIFT dataset.

        Returns
        -------
        str
            Eleven-character SWIFT identifier including a branch code.

        Notes
        -----
        Faker formatter: ``swift11``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def swift8(self, use_dataset: bool = ...) -> str:
        """Generate an eight-character SWIFT code.

        Parameters
        ----------
        use_dataset : bool, optional
            Select a code from the available SWIFT dataset.

        Returns
        -------
        str
            Eight-character SWIFT bank identifier.

        Notes
        -----
        Faker formatter: ``swift8``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ean(
        self,
        length: int = ...,
        prefixes: tuple[int | str | tuple[int | str, ...], ...] = ...,
    ) -> str:
        """Generate a EAN barcode.

        Parameters
        ----------
        length : int, optional
            Number of digits in the EAN.
        prefixes : tuple[int or str or tuple[int or str, ...], ...], optional
            Permitted prefixes for the generated barcode.

        Returns
        -------
        str
            A standard EAN barcode including its check digit.

        Notes
        -----
        Faker formatter: ``ean``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ean13(
        self,
        prefixes: tuple[int | str | tuple[int | str, ...], ...] = ...,
        leading_zero: bool | None = ...,
    ) -> str:
        """Generate a EAN-13 barcode.

        Parameters
        ----------
        prefixes : tuple[int or str or tuple[int or str, ...], ...], optional
            Permitted prefixes for the generated barcode.
        leading_zero : bool or None, optional
            Force a zero in the first position of the EAN-13 code.

        Returns
        -------
        str
            A 13-digit standard EAN barcode including its check digit.

        Notes
        -----
        Faker formatter: ``ean13``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ean8(
        self,
        prefixes: tuple[int | str | tuple[int | str, ...], ...] = ...,
    ) -> str:
        """Generate a EAN-8 barcode.

        Parameters
        ----------
        prefixes : tuple[int or str or tuple[int or str, ...], ...], optional
            Permitted prefixes for the generated barcode.

        Returns
        -------
        str
            A 8-digit standard EAN barcode including its check digit.

        Notes
        -----
        Faker formatter: ``ean8``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localizedEan(self, length: int = ...) -> str:
        """Generate a localized EAN barcode.

        Parameters
        ----------
        length : int, optional
            Number of digits in the localized EAN.

        Returns
        -------
        str
            A localized EAN barcode including its check digit.

        Notes
        -----
        Faker formatter: ``localized_ean``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localizedEan13(self) -> str:
        """Generate a localized EAN-13 barcode.

        Returns
        -------
        str
            A 13-digit localized EAN barcode including its check digit.

        Notes
        -----
        Faker formatter: ``localized_ean13``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localizedEan8(self) -> str:
        """Generate a localized EAN-8 barcode.

        Returns
        -------
        str
            A 8-digit localized EAN barcode including its check digit.

        Notes
        -----
        Faker formatter: ``localized_ean8``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def upcA(
        self,
        upc_ae_mode: bool = ...,
        base: str | None = ...,
        number_system_digit: int | None = ...,
    ) -> str:
        """Generate a UPC-A barcode.

        Parameters
        ----------
        upc_ae_mode : bool, optional
            Require a UPC-A code with a corresponding UPC-E representation.
        base : str or None, optional
            Base digits from which to construct the barcode.
        number_system_digit : int or None, optional
            First digit identifying the UPC numbering system.

        Returns
        -------
        str
            Twelve-digit UPC-A barcode.

        Notes
        -----
        Faker formatter: ``upc_a``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def upcE(
        self,
        base: str | None = ...,
        number_system_digit: int | None = ...,
        safe_mode: bool = ...,
    ) -> str:
        """Generate a UPC-E barcode.

        Parameters
        ----------
        base : str or None, optional
            Base digits from which to construct the barcode.
        number_system_digit : int or None, optional
            First digit identifying the UPC numbering system.
        safe_mode : bool, optional
            Restrict generation to codes with a reversible UPC-A conversion.

        Returns
        -------
        str
            Eight-digit UPC-E barcode.

        Notes
        -----
        Faker formatter: ``upc_e``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def color(
        self,
        hue: str | float | int | Sequence[int] | None = ...,
        luminosity: str | None = ...,
        color_format: str = ...,
    ) -> str:
        """Generate a color.

        Parameters
        ----------
        hue : str or float or int or Sequence[int] or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.
        color_format : str, optional
            Output representation for the sampled color.

        Returns
        -------
        str
            Color value in the requested representation.

        Notes
        -----
        Faker formatter: ``color``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def colorHsl(
        self,
        hue: str | float | int | Sequence[int] | None = ...,
        luminosity: str | None = ...,
    ) -> tuple[int, int, int]:
        """Generate HSL color components.

        Parameters
        ----------
        hue : str or float or int or Sequence[int] or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.

        Returns
        -------
        tuple[int, int, int]
            Hue, saturation and lightness components.

        Notes
        -----
        Faker formatter: ``color_hsl``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def colorHsv(
        self,
        hue: str | float | int | Sequence[int] | None = ...,
        luminosity: str | None = ...,
    ) -> tuple[int, int, int]:
        """Generate HSV color components.

        Parameters
        ----------
        hue : str or float or int or Sequence[int] or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.

        Returns
        -------
        tuple[int, int, int]
            Hue, saturation and value components.

        Notes
        -----
        Faker formatter: ``color_hsv``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def colorName(self) -> str:
        """Choose a named color.

        Returns
        -------
        str
            Name drawn from the available color palette.

        Notes
        -----
        Faker formatter: ``color_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def colorRgb(
        self,
        hue: str | float | int | Sequence[int] | None = ...,
        luminosity: str | None = ...,
    ) -> tuple[int, int, int]:
        """Generate integer RGB color components.

        Parameters
        ----------
        hue : str or float or int or Sequence[int] or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.

        Returns
        -------
        tuple[int, int, int]
            Red, green and blue channel values.

        Notes
        -----
        Faker formatter: ``color_rgb``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def colorRgbFloat(
        self,
        hue: str | float | int | Sequence[int] | None = ...,
        luminosity: str | None = ...,
    ) -> tuple[float, float, float]:
        """Generate normalized RGB color components.

        Parameters
        ----------
        hue : str or float or int or Sequence[int] or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.

        Returns
        -------
        tuple[float, float, float]
            Red, green and blue channel values as fractions.

        Notes
        -----
        Faker formatter: ``color_rgb_float``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def hexColor(self) -> str:
        """Generate a hexadecimal color.

        Returns
        -------
        str
            RGB value encoded as hexadecimal text.

        Notes
        -----
        Faker formatter: ``hex_color``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rgbColor(self) -> str:
        """Generate a sample RGB color.

        Returns
        -------
        str
            Red, green and blue values formatted as comma-separated text.

        Notes
        -----
        Faker formatter: ``rgb_color``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rgbCssColor(self) -> str:
        """Format an RGB color for a CSS declaration.

        Returns
        -------
        str
            RGB value formatted for use in a CSS rule.

        Notes
        -----
        Faker formatter: ``rgb_css_color``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def safeColorName(self) -> str:
        """Generate a safe color name.

        Returns
        -------
        str
            One of the web-safe color names.

        Notes
        -----
        Faker formatter: ``safe_color_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def safeHexColor(self) -> str:
        """Generate a safe hexadecimal color.

        Returns
        -------
        str
            Hexadecimal RGB value from the web-safe palette.

        Notes
        -----
        Faker formatter: ``safe_hex_color``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bs(self) -> str:
        """Compose a business phrase from local vocabulary.

        Returns
        -------
        str
            Business phrase assembled from localized vocabulary.

        Notes
        -----
        Faker formatter: ``bs``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def catchPhrase(self) -> str:
        """Generate a catch phrase.

        Returns
        -------
        str
            Catch phrase for the configured locale.

        Notes
        -----
        Faker formatter: ``catch_phrase``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def company(self) -> str:
        """Generate a company name.

        Returns
        -------
        str
            Company name for the configured locale.

        Notes
        -----
        Faker formatter: ``company``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companySuffix(self) -> str:
        """Generate a company suffix.

        Returns
        -------
        str
            Company suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``company_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def creditCardExpire(
        self,
        start: datetime.date | datetime.datetime | datetime.timedelta | str | int = ...,
        end: datetime.date | datetime.datetime | datetime.timedelta | str | int = ...,
        date_format: str = ...,
    ) -> str:
        """Select a credit card expiry date.

        Parameters
        ----------
        start : date or datetime or timedelta or str or int, optional
            Earliest expiry date in the sampling interval.
        end : date or datetime or timedelta or str or int, optional
            Latest expiry date in the sampling interval.
        date_format : str, optional
            Strftime format used to render the generated date.

        Returns
        -------
        str
            Expiration date in the requested display format.

        Notes
        -----
        Faker formatter: ``credit_card_expire``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def creditCardFull(self, card_type: CardType | None = ...) -> str:
        """Format a complete set of test card details.

        Parameters
        ----------
        card_type : CardType or None, optional
            Card category accepted by the native credit-card provider.

        Returns
        -------
        str
            Formatted cardholder, number, expiration and security code.

        Notes
        -----
        Faker formatter: ``credit_card_full``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def creditCardNumber(self, card_type: CardType | None = ...) -> str:
        """Generate a credit card number.

        Parameters
        ----------
        card_type : CardType or None, optional
            Card category accepted by the native credit-card provider.

        Returns
        -------
        str
            Test card number matching the selected card scheme.

        Notes
        -----
        Faker formatter: ``credit_card_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def creditCardProvider(self, card_type: CardType | None = ...) -> str:
        """Generate a credit card provider.

        Parameters
        ----------
        card_type : CardType or None, optional
            Card category accepted by the native credit-card provider.

        Returns
        -------
        str
            Name of the card issuer or network.

        Notes
        -----
        Faker formatter: ``credit_card_provider``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def creditCardSecurityCode(self, card_type: CardType | None = ...) -> str:
        """Generate a credit card security code.

        Parameters
        ----------
        card_type : CardType or None, optional
            Card category accepted by the native credit-card provider.

        Returns
        -------
        str
            Test security code matching the selected card scheme.

        Notes
        -----
        Faker formatter: ``credit_card_security_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cryptocurrency(self) -> tuple[str, str]:
        """Select a cryptocurrency code and name.

        Returns
        -------
        tuple[str, str]
            Cryptocurrency code and name.

        Notes
        -----
        Faker formatter: ``cryptocurrency``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cryptocurrencyCode(self) -> str:
        """Generate a cryptocurrency code.

        Returns
        -------
        str
            Ticker symbol of a selected cryptocurrency.

        Notes
        -----
        Faker formatter: ``cryptocurrency_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cryptocurrencyName(self) -> str:
        """Generate a cryptocurrency name.

        Returns
        -------
        str
            Name of a selected cryptocurrency.

        Notes
        -----
        Faker formatter: ``cryptocurrency_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currency(self) -> tuple[str, str]:
        """Select a currency code and name.

        Returns
        -------
        tuple[str, str]
            Currency code and name.

        Notes
        -----
        Faker formatter: ``currency``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currencyCode(self) -> str:
        """Generate a currency code.

        Returns
        -------
        str
            Three-letter currency identifier.

        Notes
        -----
        Faker formatter: ``currency_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currencyName(self) -> str:
        """Generate a currency name.

        Returns
        -------
        str
            Currency name in the selected language.

        Notes
        -----
        Faker formatter: ``currency_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currencySymbol(self, code: str | None = ...) -> str:
        """Select the symbol associated with a currency code.

        Parameters
        ----------
        code : str or None, optional
            Currency code whose symbol should be returned.

        Returns
        -------
        str
            Currency symbol associated with the selected code.

        Notes
        -----
        Faker formatter: ``currency_symbol``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pricetag(self) -> str:
        """Format a price using the local currency.

        Returns
        -------
        str
            Price formatted with a currency symbol.

        Notes
        -----
        Faker formatter: ``pricetag``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def amPm(self) -> str:
        """Choose a meridiem marker.

        Returns
        -------
        str
            Meridiem marker for a twelve-hour clock.

        Notes
        -----
        Faker formatter: ``am_pm``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def century(self) -> str:
        """Generate a century.

        Returns
        -------
        str
            A century expressed as text.

        Notes
        -----
        Faker formatter: ``century``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def date(
        self,
        pattern: str = ...,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
    ) -> str:
        """Generate a date.

        Parameters
        ----------
        pattern : str, optional
            Format of the date (year-month-day by default).
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        str
            Date formatted using the selected pattern.

        Notes
        -----
        Faker formatter: ``date``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateBetween(
        self,
        start_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        end_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
    ) -> datetime.date:
        """Generate a date within the requested inclusive interval.

        Parameters
        ----------
        start_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        end_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        date
            Calendar date in the selected interval.

        Notes
        -----
        Faker formatter: ``date_between``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateBetweenDates(
        self,
        date_start: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        date_end: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
    ) -> datetime.date:
        """Select a date between two calendar dates.

        Parameters
        ----------
        date_start : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        date_end : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        date
            Calendar date between the supplied endpoints.

        Notes
        -----
        Faker formatter: ``date_between_dates``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateObject(
        self,
        end_datetime: datetime.datetime | None = ...,
    ) -> datetime.date:
        """Generate a calendar date.

        Parameters
        ----------
        end_datetime : datetime or None, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        date
            Calendar date up to the requested endpoint.

        Notes
        -----
        Faker formatter: ``date_object``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateOfBirth(
        self,
        tzinfo: datetime.tzinfo | None = ...,
        minimum_age: int = ...,
        maximum_age: int = ...,
    ) -> datetime.date:
        """Generate a date of birth.

        Parameters
        ----------
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        minimum_age : int, optional
            Defaults to ``0``.
        maximum_age : int, optional
            Defaults to ``115``.

        Returns
        -------
        date
            Birth date within the requested age limits.

        Notes
        -----
        Faker formatter: ``date_of_birth``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateThisCentury(
        self,
        before_today: bool = ...,
        after_today: bool = ...,
    ) -> datetime.date:
        """Select a date within the current century.

        Parameters
        ----------
        before_today : bool, optional
            Include days in current century before today. Defaults to True.
        after_today : bool, optional
            Include days in current century after today. Defaults to False.

        Returns
        -------
        date
            Date within the current century and the requested time bounds.

        Notes
        -----
        Faker formatter: ``date_this_century``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateThisDecade(
        self,
        before_today: bool = ...,
        after_today: bool = ...,
    ) -> datetime.date:
        """Select a date within the current decade.

        Parameters
        ----------
        before_today : bool, optional
            Include days in current decade before today. Defaults to True.
        after_today : bool, optional
            Include days in current decade after today. Defaults to False.

        Returns
        -------
        date
            Date within the current decade and the requested time bounds.

        Notes
        -----
        Faker formatter: ``date_this_decade``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateThisMonth(
        self,
        before_today: bool = ...,
        after_today: bool = ...,
    ) -> datetime.date:
        """Select a date within the current month.

        Parameters
        ----------
        before_today : bool, optional
            Include days in current month before today. Defaults to True.
        after_today : bool, optional
            Include days in current month after today. Defaults to False.

        Returns
        -------
        date
            Date within the current month and the requested time bounds.

        Notes
        -----
        Faker formatter: ``date_this_month``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateThisYear(
        self,
        before_today: bool = ...,
        after_today: bool = ...,
    ) -> datetime.date:
        """Select a date within the current year.

        Parameters
        ----------
        before_today : bool, optional
            Include days in current year before today. Defaults to True.
        after_today : bool, optional
            Include days in current year after today. Defaults to False.

        Returns
        -------
        date
            Date within the current year and the requested time bounds.

        Notes
        -----
        Faker formatter: ``date_this_year``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTime(
        self,
        tzinfo: datetime.tzinfo | None = ...,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
    ) -> datetime.datetime:
        """Generate a timestamp.

        Parameters
        ----------
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        datetime
            Timestamp bounded by the selected endpoint and time zone.

        Notes
        -----
        Faker formatter: ``date_time``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeAd(
        self,
        tzinfo: datetime.tzinfo | None = ...,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        start_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
    ) -> datetime.datetime:
        """Generate a timestamp in the Common Era.

        Parameters
        ----------
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        start_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        datetime
            Timestamp inside the requested calendar interval.

        Notes
        -----
        Faker formatter: ``date_time_ad``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeBetween(
        self,
        start_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        end_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        tzinfo: datetime.tzinfo | None = ...,
    ) -> datetime.datetime:
        """Generate a datetime within the requested interval.

        Parameters
        ----------
        start_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        end_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.

        Returns
        -------
        datetime
            Timestamp in the requested date range and time zone.

        Notes
        -----
        Faker formatter: ``date_time_between``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeBetweenDates(
        self,
        datetime_start: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        datetime_end: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        tzinfo: datetime.tzinfo | None = ...,
    ) -> datetime.datetime:
        """Select a timestamp between two datetimes.

        Parameters
        ----------
        datetime_start : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        datetime_end : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.

        Returns
        -------
        datetime
            Timestamp between the supplied endpoints.

        Notes
        -----
        Faker formatter: ``date_time_between_dates``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeThisCentury(
        self,
        before_now: bool = ...,
        after_now: bool = ...,
        tzinfo: datetime.tzinfo | None = ...,
    ) -> datetime.datetime:
        """Select a timestamp within the current century.

        Parameters
        ----------
        before_now : bool, optional
            Include days in current century before today. Defaults to True.
        after_now : bool, optional
            Include days in current century after today. Defaults to False.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.

        Returns
        -------
        datetime
            Timestamp within the current century and the requested time bounds.

        Notes
        -----
        Faker formatter: ``date_time_this_century``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeThisDecade(
        self,
        before_now: bool = ...,
        after_now: bool = ...,
        tzinfo: datetime.tzinfo | None = ...,
    ) -> datetime.datetime:
        """Select a timestamp within the current decade.

        Parameters
        ----------
        before_now : bool, optional
            Include days in current decade before today. Defaults to True.
        after_now : bool, optional
            Include days in current decade after today. Defaults to False.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.

        Returns
        -------
        datetime
            Timestamp within the current decade and the requested time bounds.

        Notes
        -----
        Faker formatter: ``date_time_this_decade``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeThisMonth(
        self,
        before_now: bool = ...,
        after_now: bool = ...,
        tzinfo: datetime.tzinfo | None = ...,
    ) -> datetime.datetime:
        """Select a timestamp within the current month.

        Parameters
        ----------
        before_now : bool, optional
            Include days in current month before today. Defaults to True.
        after_now : bool, optional
            Include days in current month after today. Defaults to False.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.

        Returns
        -------
        datetime
            Timestamp within the current month and the requested time bounds.

        Notes
        -----
        Faker formatter: ``date_time_this_month``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeThisYear(
        self,
        before_now: bool = ...,
        after_now: bool = ...,
        tzinfo: datetime.tzinfo | None = ...,
    ) -> datetime.datetime:
        """Select a timestamp within the current year.

        Parameters
        ----------
        before_now : bool, optional
            Include days in current year before today. Defaults to True.
        after_now : bool, optional
            Include days in current year after today. Defaults to False.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.

        Returns
        -------
        datetime
            Timestamp within the current year and the requested time bounds.

        Notes
        -----
        Faker formatter: ``date_time_this_year``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dayOfMonth(self) -> str:
        """Generate a day of the month.

        Returns
        -------
        str
            Day number within a month, formatted as text.

        Notes
        -----
        Faker formatter: ``day_of_month``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dayOfWeek(self) -> str:
        """Generate a day of the week.

        Returns
        -------
        str
            Day name in the selected language.

        Notes
        -----
        Faker formatter: ``day_of_week``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def futureDate(
        self,
        end_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
    ) -> datetime.date:
        """Generate a future date.

        Parameters
        ----------
        end_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        date
            A date after today and within the selected interval.

        Notes
        -----
        Faker formatter: ``future_date``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def futureDatetime(
        self,
        end_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        tzinfo: datetime.tzinfo | None = ...,
    ) -> datetime.datetime:
        """Generate a future timestamp.

        Parameters
        ----------
        end_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.

        Returns
        -------
        datetime
            A timestamp between the present and the selected endpoint.

        Notes
        -----
        Faker formatter: ``future_datetime``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def iso8601(
        self,
        tzinfo: datetime.tzinfo | None = ...,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        sep: str = ...,
        timespec: str = ...,
    ) -> str:
        """Format a timestamp in ISO 8601 notation.

        Parameters
        ----------
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        sep : str, optional
            Separator between date and time, defaults to 'T'.
        timespec : str, optional
            Format specifier for the time part, defaults to 'auto' - see
            datetime.isoformat() documentation.

        Returns
        -------
        str
            Timestamp formatted according to ISO 8601.

        Notes
        -----
        Faker formatter: ``iso8601``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def month(self) -> str:
        """Generate a month.

        Returns
        -------
        str
            Month number formatted as text.

        Notes
        -----
        Faker formatter: ``month``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def monthName(self) -> str:
        """Generate a month name.

        Returns
        -------
        str
            Month name in the selected language.

        Notes
        -----
        Faker formatter: ``month_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pastDate(
        self,
        start_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        tzinfo: datetime.tzinfo | None = ...,
    ) -> datetime.date:
        """Generate a past date.

        Parameters
        ----------
        start_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.

        Returns
        -------
        date
            A date before today and within the selected interval.

        Notes
        -----
        Faker formatter: ``past_date``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pastDatetime(
        self,
        start_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        tzinfo: datetime.tzinfo | None = ...,
    ) -> datetime.datetime:
        """Generate a past timestamp.

        Parameters
        ----------
        start_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.

        Returns
        -------
        datetime
            A timestamp between the selected starting point and the present.

        Notes
        -----
        Faker formatter: ``past_datetime``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pytimezone(self, *args: Any, **kwargs: Any) -> datetime.tzinfo | None:
        """Select a Python time zone.

        Parameters
        ----------
        *args : Any
            Positional arguments for selecting a time zone.
        **kwargs : Any
            Named options for selecting a time zone.

        Returns
        -------
        tzinfo or None
            Time zone usable as a datetime tzinfo value.

        Notes
        -----
        Faker formatter: ``pytimezone``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def time(
        self,
        pattern: str = ...,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
    ) -> str:
        """Generate a time.

        Parameters
        ----------
        pattern : str, optional
            Format.
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        str
            Time of day formatted with the selected pattern.

        Notes
        -----
        Faker formatter: ``time``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def timeDelta(
        self,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
    ) -> datetime.timedelta:
        """Generate a duration within the selected interval.

        Parameters
        ----------
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        timedelta
            Duration within the requested range.

        Notes
        -----
        Faker formatter: ``time_delta``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def timeObject(
        self,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
    ) -> datetime.time:
        """Generate a time of day.

        Parameters
        ----------
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        time
            Time of day represented as a Python time object.

        Notes
        -----
        Faker formatter: ``time_object``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def timeSeries(
        self,
        start_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        end_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        precision: float | None = ...,
        distrib: Callable[[datetime.datetime], float] | None = ...,
        tzinfo: datetime.tzinfo | None = ...,
    ) -> Iterator[tuple[datetime.datetime, Any]]:
        """Generate a sequence of timestamped values.

        Parameters
        ----------
        start_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        end_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        precision : float or None, optional
            A float representing the time interval between data points.
        distrib : Callable[[datetime], float] or None, optional
            A callable that accepts a datetime object and returns a value.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.

        Returns
        -------
        Iterator[tuple[datetime, Any]]
            Iterator of timestamps and sampled values at the chosen interval.

        Notes
        -----
        Faker formatter: ``time_series``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def timezone(self) -> str:
        """Select a time zone identifier.

        Returns
        -------
        str
            Time zone identifier in the configured region.

        Notes
        -----
        Faker formatter: ``timezone``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def unixTime(
        self,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        start_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
    ) -> float:
        """Generate a Unix timestamp.

        Parameters
        ----------
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        start_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.

        Returns
        -------
        float
            Seconds since the Unix epoch.

        Notes
        -----
        Faker formatter: ``unix_time``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def year(self) -> str:
        """Generate a year.

        Returns
        -------
        str
            Year represented as digits.

        Notes
        -----
        Faker formatter: ``year``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def doi(self) -> str:
        """Generate a sample DOI.

        Returns
        -------
        str
            Digital object identifier containing a prefix and suffix.

        Notes
        -----
        Faker formatter: ``doi``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def emoji(self) -> str:
        """Generate an emoji.

        Returns
        -------
        str
            An emoji character from the selected category.

        Notes
        -----
        Faker formatter: ``emoji``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def fileExtension(self, category: str | None = ...) -> str:
        """Generate a file extension.

        Parameters
        ----------
        category : str or None, optional
            File category from which to select a format.

        Returns
        -------
        str
            File extension associated with the chosen category.

        Notes
        -----
        Faker formatter: ``file_extension``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def fileName(
        self,
        category: str | None = ...,
        extension: str | None = ...,
    ) -> str:
        """Generate a file name.

        Parameters
        ----------
        category : str or None, optional
            File category from which to select a format.
        extension : str or None, optional
            File extension to append to the generated name.

        Returns
        -------
        str
            File name with the requested extension or category.

        Notes
        -----
        Faker formatter: ``file_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def filePath(
        self,
        depth: int = ...,
        category: str | None = ...,
        extension: str | Sequence[str] | None = ...,
        absolute: bool | None = ...,
        file_system_rule: Literal["linux", "windows"] = ...,
        allowed_path_traversal_elements: Sequence[str] | None = ...,
    ) -> str:
        """Build a path to a generated file.

        Parameters
        ----------
        depth : int, optional
            Number of directory levels in the generated path.
        category : str or None, optional
            File category from which to select a format.
        extension : str or Sequence[str] or None, optional
            File extension to append to the generated name.
        absolute : bool or None, optional
            Start the generated path at the filesystem root.
        file_system_rule : Literal['linux', 'windows'], optional
            Filesystem convention used to construct path segments.
        allowed_path_traversal_elements : Sequence[str] or None, optional
            Traversal segments allowed in the generated path.

        Returns
        -------
        str
            File path with the selected depth, category and extension.

        Notes
        -----
        Faker formatter: ``file_path``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mimeType(self, category: str | None = ...) -> str:
        """Select a media type for the requested file category.

        Parameters
        ----------
        category : str or None, optional
            File category from which to select a format.

        Returns
        -------
        str
            Media type for a format in the chosen file category.

        Notes
        -----
        Faker formatter: ``mime_type``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def unixDevice(self, prefix: str | None = ...) -> str:
        """Build a Unix device path.

        Parameters
        ----------
        prefix : str or None, optional
            Device path prefix to use before the generated name.

        Returns
        -------
        str
            Unix device path using the requested prefix.

        Notes
        -----
        Faker formatter: ``unix_device``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def unixPartition(self, prefix: str | None = ...) -> str:
        """Build a Unix partition path.

        Parameters
        ----------
        prefix : str or None, optional
            Device path prefix to use before the generated name.

        Returns
        -------
        str
            Device path including a partition number.

        Notes
        -----
        Faker formatter: ``unix_partition``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def coordinate(
        self,
        center: float | None = ...,
        radius: float | int = ...,
    ) -> Decimal:
        """Generate a coordinate.

        Parameters
        ----------
        center : float or None, optional
            Center coordinate around which to generate a value.
        radius : float or int, optional
            Distance from the center within which to generate a coordinate.

        Returns
        -------
        Decimal
            Coordinate sampled around the specified center and radius.

        Notes
        -----
        Faker formatter: ``coordinate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def latitude(self) -> Decimal:
        """Generate a latitude.

        Returns
        -------
        Decimal
            Latitude in decimal degrees.

        Notes
        -----
        Faker formatter: ``latitude``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def latlng(self) -> tuple[Decimal, Decimal]:
        """Select a latitude and longitude pair.

        Returns
        -------
        tuple[Decimal, Decimal]
            Latitude and longitude in degrees.

        Notes
        -----
        Faker formatter: ``latlng``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localLatlng(
        self,
        country_code: str = ...,
        coords_only: bool = ...,
    ) -> tuple[str, ...] | None:
        """Select geographic data for a location in the selected country.

        Parameters
        ----------
        country_code : str, optional
            Country code used to select the geographic data.
        coords_only : bool, optional
            Return coordinates without the associated location metadata.

        Returns
        -------
        tuple[str, ...] or None
            Coordinates and location metadata for the chosen country.

        Notes
        -----
        Faker formatter: ``local_latlng``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def locationOnLand(self, coords_only: bool = ...) -> tuple[str, ...]:
        """Generate a location on land.

        Parameters
        ----------
        coords_only : bool, optional
            Return coordinates without the associated location metadata.

        Returns
        -------
        tuple[str, ...]
            Coordinates on land with optional locality metadata.

        Notes
        -----
        Faker formatter: ``location_on_land``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def longitude(self) -> Decimal:
        """Generate a longitude.

        Returns
        -------
        Decimal
            Longitude in decimal degrees.

        Notes
        -----
        Faker formatter: ``longitude``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def asciiCompanyEmail(self) -> str:
        """Generate a sample ASCII company email.

        Returns
        -------
        str
            ASCII email address associated with a generated company.

        Notes
        -----
        Faker formatter: ``ascii_company_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def asciiEmail(self) -> str:
        """Generate a sample ASCII email address.

        Returns
        -------
        str
            Email address using only ASCII characters.

        Notes
        -----
        Faker formatter: ``ascii_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def asciiFreeEmail(self) -> str:
        """Generate a sample ASCII free email.

        Returns
        -------
        str
            ASCII address at a free email provider.

        Notes
        -----
        Faker formatter: ``ascii_free_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def asciiSafeEmail(self) -> str:
        """Generate a sample ASCII safe email.

        Returns
        -------
        str
            ASCII address using a reserved example domain.

        Notes
        -----
        Faker formatter: ``ascii_safe_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyEmail(self) -> str:
        """Generate a company email.

        Returns
        -------
        str
            Email address at a generated company domain.

        Notes
        -----
        Faker formatter: ``company_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dga(
        self,
        year: int | None = ...,
        month: int | None = ...,
        day: int | None = ...,
        tld: str | None = ...,
        length: int | None = ...,
    ) -> str:
        """Generate a domain from calendar inputs.

        Parameters
        ----------
        year : int or None, optional
            Year used to seed the domain algorithm.
        month : int or None, optional
            Calendar month used to seed the domain algorithm.
        day : int or None, optional
            Day of the month used to seed the domain algorithm.
        tld : str or None, optional
            Top-level domain for the generated host.
        length : int or None, optional
            Length of the generated domain label.

        Returns
        -------
        str
            Domain name derived from the supplied calendar inputs.

        Notes
        -----
        Faker formatter: ``dga``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def domainName(self, levels: int = ...) -> str:
        """Generate a domain name.

        Parameters
        ----------
        levels : int, optional
            Number of domain-name levels to generate.

        Returns
        -------
        str
            Domain composed from the selected number of labels and suffix.

        Notes
        -----
        Faker formatter: ``domain_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def domainWord(self) -> str:
        """Generate a domain word.

        Returns
        -------
        str
            Word suitable for use in a hostname label.

        Notes
        -----
        Faker formatter: ``domain_word``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def email(self, safe: bool = ..., domain: str | None = ...) -> str:
        """Generate an email address using the configured locale.

        Parameters
        ----------
        safe : bool, optional
            Restrict the address to a reserved example domain.
        domain : str or None, optional
            Domain to use after the at sign.

        Returns
        -------
        str
            Email address using the requested domain policy.

        Notes
        -----
        Faker formatter: ``email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def freeEmail(self) -> str:
        """Generate a free email.

        Returns
        -------
        str
            Email address at a free email provider.

        Notes
        -----
        Faker formatter: ``free_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def freeEmailDomain(self) -> str:
        """Generate a free email domain.

        Returns
        -------
        str
            Domain of a free email provider.

        Notes
        -----
        Faker formatter: ``free_email_domain``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def hostname(self, levels: int = ...) -> str:
        """Generate a hostname.

        Parameters
        ----------
        levels : int, optional
            Number of domain-name levels to generate.

        Returns
        -------
        str
            Host label combined with a generated domain.

        Notes
        -----
        Faker formatter: ``hostname``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def httpMethod(self) -> str:
        """Generate a sample HTTP method.

        Returns
        -------
        str
            HTTP request method token.

        Notes
        -----
        Faker formatter: ``http_method``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def httpStatusCode(self, include_unassigned: bool = ...) -> int:
        """Generate a sample HTTP status code.

        Parameters
        ----------
        include_unassigned : bool, optional
            Whether to include status codes which have not yet been assigned or are
            unused.

        Returns
        -------
        int
            Three-digit HTTP response status code.

        Notes
        -----
        Faker formatter: ``http_status_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ianaId(self) -> str:
        """Generate a sample IANA ID.

        Returns
        -------
        str
            Identifier formatted for an IANA record.

        Notes
        -----
        Faker formatter: ``iana_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def imageUrl(
        self,
        width: int | None = ...,
        height: int | None = ...,
        placeholder_url: str | None = ...,
    ) -> str:
        """Build a placeholder image URL.

        Parameters
        ----------
        width : int or None, optional
            Optional image width.
        height : int or None, optional
            Optional image height.
        placeholder_url : str or None, optional
            Optional template string of image URLs from custom placeholder service.
            String must contain ``{width}`` and ``{height}`` placeholders, eg:
            ``https:/example.com/{width}/{height}``.

        Returns
        -------
        str
            URL for a placeholder image of the requested size.

        Notes
        -----
        Faker formatter: ``image_url``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ipv4(
        self,
        network: bool = ...,
        address_class: str | None = ...,
        private: str | None = ...,
    ) -> str:
        """Generate an IPv4 address or network.

        Parameters
        ----------
        network : bool, optional
            Network address.
        address_class : str or None, optional
            IPv4 address class (a, b, or c).
        private : str or None, optional
            Public or private.

        Returns
        -------
        str
            IPv4 address or network in dotted decimal notation.

        Notes
        -----
        Faker formatter: ``ipv4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ipv4NetworkClass(self) -> str:
        """Generate an IPv4 network class.

        Returns
        -------
        str
            IPv4 network class.

        Notes
        -----
        Faker formatter: ``ipv4_network_class``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ipv4Private(
        self,
        network: bool = ...,
        address_class: str | None = ...,
    ) -> str:
        """Select a private IPv4 address.

        Parameters
        ----------
        network : bool, optional
            Network address.
        address_class : str or None, optional
            IPv4 address class (a, b, or c).

        Returns
        -------
        str
            Address in a private IPv4 range.

        Notes
        -----
        Faker formatter: ``ipv4_private``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ipv4Public(
        self,
        network: bool = ...,
        address_class: str | None = ...,
    ) -> str:
        """Select a public IPv4 address.

        Parameters
        ----------
        network : bool, optional
            Network address.
        address_class : str or None, optional
            IPv4 address class (a, b, or c).

        Returns
        -------
        str
            Address in the public IPv4 range.

        Notes
        -----
        Faker formatter: ``ipv4_public``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ipv6(self, network: bool = ...) -> str:
        """Generate an IPv6 address or network.

        Parameters
        ----------
        network : bool, optional
            Return a network specification instead of a host address.

        Returns
        -------
        str
            IPv6 address or network in hexadecimal notation.

        Notes
        -----
        Faker formatter: ``ipv6``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def macAddress(self, multicast: bool = ...) -> str:
        """Generate a sample MAC address.

        Parameters
        ----------
        multicast : bool, optional
            Multicast address.

        Returns
        -------
        str
            Hardware address in MAC notation.

        Notes
        -----
        Faker formatter: ``mac_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nicHandle(self, suffix: str = ...) -> str:
        """Generate a sample NIC handle.

        Parameters
        ----------
        suffix : str, optional
            Suffix appended to each network contact handle.

        Returns
        -------
        str
            Network contact identifier with the requested suffix.

        Notes
        -----
        Faker formatter: ``nic_handle``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nicHandles(self, count: int = ..., suffix: str = ...) -> list[str]:
        """Generate NIC handles.

        Parameters
        ----------
        count : int, optional
            Number of records to generate.
        suffix : str, optional
            Suffix appended to each network contact handle.

        Returns
        -------
        list[str]
            List of network contact identifiers with the requested suffix.

        Notes
        -----
        Faker formatter: ``nic_handles``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def portNumber(
        self,
        is_system: bool = ...,
        is_user: bool = ...,
        is_dynamic: bool = ...,
    ) -> int:
        """Generate a port number.

        Parameters
        ----------
        is_system : bool, optional
            System or well-known ports.
        is_user : bool, optional
            User or registered ports.
        is_dynamic : bool, optional
            Dynamic / private / ephemeral ports.

        Returns
        -------
        int
            Port number from the selected range.

        Notes
        -----
        Faker formatter: ``port_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ripeId(self) -> str:
        """Generate a sample RIPE ID.

        Returns
        -------
        str
            Network registry identifier in RIPE format.

        Notes
        -----
        Faker formatter: ``ripe_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def safeDomainName(self) -> str:
        """Generate a safe domain name.

        Returns
        -------
        str
            Domain reserved for use in examples.

        Notes
        -----
        Faker formatter: ``safe_domain_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def safeEmail(self) -> str:
        """Generate a safe email.

        Returns
        -------
        str
            Email address at a reserved example domain.

        Notes
        -----
        Faker formatter: ``safe_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def slug(self, value: str | None = ...) -> str:
        """Normalize text into a URL slug.

        Parameters
        ----------
        value : str or None, optional
            Source text to normalize into a URL slug.

        Returns
        -------
        str
            URL-safe representation of the supplied or generated text.

        Notes
        -----
        Faker formatter: ``slug``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tld(self) -> str:
        """Generate a top-level domain.

        Returns
        -------
        str
            Top-level domain suffix.

        Notes
        -----
        Faker formatter: ``tld``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def uri(self, schemes: list[str] | None = ..., deep: int | None = ...) -> str:
        """Generate a sample URI.

        Parameters
        ----------
        schemes : list[str] or None, optional
            A list of strings to use as schemes, one will chosen randomly. If None,
            it will generate http and https uris. Passing an empty list will result
            in schemeless uri generation like "://domain.com/index.html".
        deep : int or None, optional
            An integer specifying how many path components the URI should have..

        Returns
        -------
        str
            URI assembled from the chosen scheme, host and path.

        Notes
        -----
        Faker formatter: ``uri``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def uriExtension(self) -> str:
        """Generate a sample URI extension.

        Returns
        -------
        str
            File extension suitable for a URI path.

        Notes
        -----
        Faker formatter: ``uri_extension``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def uriPage(self) -> str:
        """Generate a sample URI page.

        Returns
        -------
        str
            Page name suitable for a URI path.

        Notes
        -----
        Faker formatter: ``uri_page``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def uriPath(self, deep: int | None = ...) -> str:
        """Generate a sample URI path.

        Parameters
        ----------
        deep : int or None, optional
            Number of nested segments in the URI path.

        Returns
        -------
        str
            URI path containing the requested number of segments.

        Notes
        -----
        Faker formatter: ``uri_path``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def url(self, schemes: list[str] | None = ...) -> str:
        """Generate a URL.

        Parameters
        ----------
        schemes : list[str] or None, optional
            A list of strings to use as schemes, one will chosen randomly. If None,
            it will generate http and https urls. Passing an empty list will result
            in schemeless url generation like "://domain.com".

        Returns
        -------
        str
            URL assembled from the requested scheme and domain.

        Notes
        -----
        Faker formatter: ``url``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def userName(self) -> str:
        """Generate a username.

        Returns
        -------
        str
            Username derived from the configured name patterns.

        Notes
        -----
        Faker formatter: ``user_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def isbn10(self, separator: str = ...) -> str:
        """Generate a sample ISBN-10.

        Parameters
        ----------
        separator : str, optional
            Separator used to format the generated identifier.

        Returns
        -------
        str
            Ten-digit book identifier including its check character.

        Notes
        -----
        Faker formatter: ``isbn10``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def isbn13(self, separator: str = ...) -> str:
        """Generate a sample ISBN-13.

        Parameters
        ----------
        separator : str, optional
            Separator used to format the generated identifier.

        Returns
        -------
        str
            Thirteen-digit book identifier including its check digit.

        Notes
        -----
        Faker formatter: ``isbn13``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def job(self) -> str:
        """Generate a job title.

        Returns
        -------
        str
            Job for the configured locale.

        Notes
        -----
        Faker formatter: ``job``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jobFemale(self) -> str:
        """Select a job title from the female name data.

        Returns
        -------
        str
            Job title drawn from the female locale data.

        Notes
        -----
        Faker formatter: ``job_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jobMale(self) -> str:
        """Select a job title from the male name data.

        Returns
        -------
        str
            Job title drawn from the male locale data.

        Notes
        -----
        Faker formatter: ``job_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def getWordsList(
        self,
        part_of_speech: str | None = ...,
        ext_word_list: Sequence[str] | None = ...,
    ) -> list[str]:
        """Return the word list used by the locale.

        Parameters
        ----------
        part_of_speech : str or None, optional
            Part-of-speech category supported by the locale's provider.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.

        Returns
        -------
        list[str]
            Word population used for subsequent sampling.

        Notes
        -----
        Faker formatter: ``get_words_list``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def paragraph(
        self,
        nb_sentences: int = ...,
        variable_nb_sentences: bool = ...,
        ext_word_list: Sequence[str] | None = ...,
    ) -> str:
        """Generate a paragraph.

        Parameters
        ----------
        nb_sentences : int, optional
            Requested number of sentences before any size variation.
        variable_nb_sentences : bool, optional
            Vary the number of sentences around nb_sentences.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.

        Returns
        -------
        str
            Paragraph assembled from generated sentences.

        Notes
        -----
        Faker formatter: ``paragraph``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def paragraphs(
        self,
        nb: int = ...,
        ext_word_list: Sequence[str] | None = ...,
    ) -> list[str]:
        """Generate paragraphs.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.

        Returns
        -------
        list[str]
            List of independently generated paragraphs.

        Notes
        -----
        Faker formatter: ``paragraphs``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sentence(
        self,
        nb_words: int = ...,
        variable_nb_words: bool = ...,
        ext_word_list: Sequence[str] | None = ...,
    ) -> str:
        """Generate a sentence.

        Parameters
        ----------
        nb_words : int, optional
            Requested number of words before any size variation.
        variable_nb_words : bool, optional
            Vary the number of words around nb_words.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.

        Returns
        -------
        str
            Sentence composed from the selected word population.

        Notes
        -----
        Faker formatter: ``sentence``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sentences(
        self,
        nb: int = ...,
        ext_word_list: Sequence[str] | None = ...,
    ) -> list[str]:
        """Generate sentences.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.

        Returns
        -------
        list[str]
            List of sentences drawn from the selected vocabulary.

        Notes
        -----
        Faker formatter: ``sentences``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def text(
        self,
        max_nb_chars: int = ...,
        ext_word_list: Sequence[str] | None = ...,
    ) -> str:
        """Generate localized text within the requested character limit.

        Parameters
        ----------
        max_nb_chars : int, optional
            Maximum length of the generated text, including whitespace.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.

        Returns
        -------
        str
            Localized prose within the requested character limit.

        Notes
        -----
        Faker formatter: ``text``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def texts(
        self,
        nb_texts: int = ...,
        max_nb_chars: int = ...,
        ext_word_list: Sequence[str] | None = ...,
    ) -> list[str]:
        """Generate texts.

        Parameters
        ----------
        nb_texts : int, optional
            Number of text blocks to generate.
        max_nb_chars : int, optional
            Maximum length of the generated text, including whitespace.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.

        Returns
        -------
        list[str]
            List of text passages that respect the requested length limit.

        Notes
        -----
        Faker formatter: ``texts``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def word(
        self,
        part_of_speech: str | None = ...,
        ext_word_list: Sequence[str] | None = ...,
    ) -> str:
        """Generate a word.

        Parameters
        ----------
        part_of_speech : str or None, optional
            Part-of-speech category supported by the locale's provider.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.

        Returns
        -------
        str
            Word drawn from the supplied vocabulary or the locale data.

        Notes
        -----
        Faker formatter: ``word``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def words(
        self,
        nb: int = ...,
        ext_word_list: list[str] | None = ...,
        part_of_speech: str | None = ...,
        unique: bool = ...,
    ) -> list[str]:
        """Generate words.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.
        ext_word_list : list[str] or None, optional
            Replacement word population used instead of locale data.
        part_of_speech : str or None, optional
            Part-of-speech category supported by the locale's provider.
        unique : bool, optional
            Require distinct elements within the generated sample.

        Returns
        -------
        list[str]
            Words sampled with the selected size and uniqueness policy.

        Notes
        -----
        Faker formatter: ``words``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def binary(self, length: int = ...) -> bytes:
        """Generate a binary.

        Parameters
        ----------
        length : int, optional
            Number of bytes to produce.

        Returns
        -------
        bytes
            Random bytes of the requested length.

        Notes
        -----
        Faker formatter: ``binary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def boolean(self, chance_of_getting_true: int = ...) -> bool:
        """Generate a boolean with the requested probability of being true.

        Parameters
        ----------
        chance_of_getting_true : int, optional
            Percentage probability of returning True.

        Returns
        -------
        bool
            Boolean sampled with the requested probability of true.

        Notes
        -----
        Faker formatter: ``boolean``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def csv(
        self,
        header: Sequence[str] | None = ...,
        data_columns: tuple[str, str] = ...,
        num_rows: int = ...,
        include_row_ids: bool = ...,
    ) -> str:
        """Serialize generated records as CSV.

        Parameters
        ----------
        header : Sequence[str] or None, optional
            Include a row of column names in the output.
        data_columns : tuple[str, str], optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of generated data rows.
        include_row_ids : bool, optional
            Include a row identifier in the generated output.

        Returns
        -------
        str
            Comma-separated rows in the requested column layout.

        Notes
        -----
        Faker formatter: ``csv``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dsv(
        self,
        dialect: str = ...,
        header: Sequence[str] | None = ...,
        data_columns: tuple[str, str] = ...,
        num_rows: int = ...,
        include_row_ids: bool = ...,
        **fmtparams: Any,
    ) -> str:
        """Serialize generated records as DSV.

        Parameters
        ----------
        dialect : str, optional
            CSV dialect used to quote and separate fields.
        header : Sequence[str] or None, optional
            Include a row of column names in the output.
        data_columns : tuple[str, str], optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of generated data rows.
        include_row_ids : bool, optional
            Include a row identifier in the generated output.
        **fmtparams : Any
            Formatting options forwarded to the native CSV writer.

        Returns
        -------
        str
            Delimited rows serialized with the selected dialect.

        Notes
        -----
        Faker formatter: ``dsv``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def fixedWidth(
        self,
        data_columns: list[tuple[int, str] | tuple[int, str, dict[str, Any]]]
        | None = ...,
        num_rows: int = ...,
        align: str = ...,
    ) -> str:
        """Serialize records into fixed-width columns.

        Parameters
        ----------
        data_columns : list or None, optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of rows the generator will yield.
        align : str, optional
            Positioning of the value. (left, middle, right).

        Returns
        -------
        str
            Text records with fixed-width columns.

        Notes
        -----
        Faker formatter: ``fixed_width``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def image(
        self,
        size: tuple[int, int] = ...,
        image_format: str = ...,
        hue: int | Sequence[int] | str | None = ...,
        luminosity: str | None = ...,
    ) -> bytes:
        """Generate an image.

        Parameters
        ----------
        size : tuple[int, int], optional
            Width and height of the generated image in pixels.
        image_format : str, optional
            Image encoding supported by the native image provider.
        hue : int or Sequence[int] or str or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.

        Returns
        -------
        bytes
            Image bytes encoded in the requested format and dimensions.

        Notes
        -----
        Faker formatter: ``image``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def json(
        self,
        data_columns: list | None = ...,
        num_rows: int = ...,
        indent: int | None = ...,
        cls: type[encoder.JSONEncoder] | None = ...,
    ) -> str:
        """Serialize generated records as JSON.

        Parameters
        ----------
        data_columns : list or None, optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of rows the returned.
        indent : int or None, optional
            Number of spaces to indent the fields.
        cls : type[encoder.JSONEncoder] or None, optional
            Optional json encoder to use for non-standard objects such as datetimes.

        Returns
        -------
        str
            JSON text containing the generated rows.

        Notes
        -----
        Faker formatter: ``json``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jsonBytes(
        self,
        data_columns: list | None = ...,
        num_rows: int = ...,
        indent: int | None = ...,
        cls: type[encoder.JSONEncoder] | None = ...,
    ) -> bytes:
        """Serialize generated records as JSON bytes.

        Parameters
        ----------
        data_columns : list or None, optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of generated data rows.
        indent : int or None, optional
            Indentation level for nested JSON elements.
        cls : type[encoder.JSONEncoder] or None, optional
            Encoder class for serializing the generated records.

        Returns
        -------
        bytes
            Encoded JSON document for the generated records.

        Notes
        -----
        Faker formatter: ``json_bytes``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def md5(self) -> str:
        """Compute an MD5 digest of generated data.

        Returns
        -------
        str
            Digest encoded as hexadecimal text.

        Notes
        -----
        Faker formatter: ``md5``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def md5(self, raw_output: Literal[True]) -> bytes:
        """Compute an MD5 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[True]
            Return digest bytes when True, or hexadecimal text when False.

        Returns
        -------
        bytes
            Raw digest bytes.

        Notes
        -----
        Faker formatter: ``md5``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def md5(self, raw_output: Literal[False]) -> str:
        """Compute an MD5 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[False]
            Return digest bytes when True, or hexadecimal text when False.

        Returns
        -------
        str
            Digest encoded as hexadecimal text.

        Notes
        -----
        Faker formatter: ``md5``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nullBoolean(self) -> bool | None:
        """Select a boolean value or None.

        Returns
        -------
        bool or None
            Boolean or None selected by the provider.

        Notes
        -----
        Faker formatter: ``null_boolean``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def password(
        self,
        length: int = ...,
        special_chars: bool = ...,
        digits: bool = ...,
        upper_case: bool = ...,
        lower_case: bool = ...,
    ) -> str:
        """Generate a test password from the selected character categories.

        Parameters
        ----------
        length : int, optional
            Number of characters in the password.
        special_chars : bool, optional
            Include special characters in the password alphabet.
        digits : bool, optional
            Number of digits in the generated integer.
        upper_case : bool, optional
            Include uppercase letters in the password alphabet.
        lower_case : bool, optional
            Include lowercase letters in the password alphabet.

        Returns
        -------
        str
            Test string drawn from the enabled character categories.

        Notes
        -----
        Faker formatter: ``password``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def psv(
        self,
        header: Sequence[str] | None = ...,
        data_columns: tuple[str, str] = ...,
        num_rows: int = ...,
        include_row_ids: bool = ...,
    ) -> str:
        """Serialize generated records as PSV.

        Parameters
        ----------
        header : Sequence[str] or None, optional
            Include a row of column names in the output.
        data_columns : tuple[str, str], optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of generated data rows.
        include_row_ids : bool, optional
            Include a row identifier in the generated output.

        Returns
        -------
        str
            Pipe-separated records.

        Notes
        -----
        Faker formatter: ``psv``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha1(self) -> str:
        """Compute a SHA-1 digest of generated data.

        Returns
        -------
        str
            Digest encoded as hexadecimal text.

        Notes
        -----
        Faker formatter: ``sha1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha1(self, raw_output: Literal[True]) -> bytes:
        """Compute a SHA-1 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[True]
            Return digest bytes when True, or hexadecimal text when False.

        Returns
        -------
        bytes
            Raw digest bytes.

        Notes
        -----
        Faker formatter: ``sha1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha1(self, raw_output: Literal[False]) -> str:
        """Compute a SHA-1 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[False]
            Return digest bytes when True, or hexadecimal text when False.

        Returns
        -------
        str
            Digest encoded as hexadecimal text.

        Notes
        -----
        Faker formatter: ``sha1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha256(self) -> str:
        """Compute a SHA-256 digest of generated data.

        Returns
        -------
        str
            Digest encoded as hexadecimal text.

        Notes
        -----
        Faker formatter: ``sha256``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha256(self, raw_output: Literal[True]) -> bytes:
        """Compute a SHA-256 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[True]
            Return digest bytes when True, or hexadecimal text when False.

        Returns
        -------
        bytes
            Raw digest bytes.

        Notes
        -----
        Faker formatter: ``sha256``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha256(self, raw_output: Literal[False]) -> str:
        """Compute a SHA-256 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[False]
            Return digest bytes when True, or hexadecimal text when False.

        Returns
        -------
        str
            Digest encoded as hexadecimal text.

        Notes
        -----
        Faker formatter: ``sha256``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tar(
        self,
        uncompressed_size: int = ...,
        num_files: int = ...,
        min_file_size: int = ...,
        compression: str | None = ...,
    ) -> bytes:
        """Build a TAR archive with generated file contents.

        Parameters
        ----------
        uncompressed_size : int, optional
            Target size in bytes before compression.
        num_files : int, optional
            Number of files to include in the generated archive.
        min_file_size : int, optional
            Minimum size of an individual archive member in bytes.
        compression : str or None, optional
            Compression method used to write the archive.

        Returns
        -------
        bytes
            Archive bytes containing the generated files.

        Notes
        -----
        Faker formatter: ``tar``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tsv(
        self,
        header: Sequence[str] | None = ...,
        data_columns: tuple[str, str] = ...,
        num_rows: int = ...,
        include_row_ids: bool = ...,
    ) -> str:
        """Serialize generated records as TSV.

        Parameters
        ----------
        header : Sequence[str] or None, optional
            Include a row of column names in the output.
        data_columns : tuple[str, str], optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of generated data rows.
        include_row_ids : bool, optional
            Include a row identifier in the generated output.

        Returns
        -------
        str
            Tab-separated records.

        Notes
        -----
        Faker formatter: ``tsv``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid1(self) -> str:
        """Generate a version 1 UUID in the requested representation.

        Returns
        -------
        str
            Version 1 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid1(self, cast_to: None) -> UUID:
        """Generate a version 1 UUID in the requested representation.

        Parameters
        ----------
        cast_to : None
            UUID conversion function. None keeps the UUID object.

        Returns
        -------
        UUID
            Version 1 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid1(self, cast_to: Callable[[UUID], str]) -> str:
        """Generate a version 1 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], str]
            UUID conversion function. None keeps the UUID object.

        Returns
        -------
        str
            Version 1 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid1(self, cast_to: Callable[[UUID], bytes]) -> bytes:
        """Generate a version 1 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], bytes]
            UUID conversion function. None keeps the UUID object.

        Returns
        -------
        bytes
            Version 1 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid4(self) -> str:
        """Generate a version 4 UUID in the requested representation.

        Returns
        -------
        str
            Version 4 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid4(self, cast_to: None) -> UUID:
        """Generate a version 4 UUID in the requested representation.

        Parameters
        ----------
        cast_to : None
            UUID conversion function. None keeps the UUID object.

        Returns
        -------
        UUID
            Version 4 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid4(self, cast_to: Callable[[UUID], str]) -> str:
        """Generate a version 4 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], str]
            UUID conversion function. None keeps the UUID object.

        Returns
        -------
        str
            Version 4 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid4(self, cast_to: Callable[[UUID], bytes]) -> bytes:
        """Generate a version 4 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], bytes]
            UUID conversion function. None keeps the UUID object.

        Returns
        -------
        bytes
            Version 4 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid7(self) -> str:
        """Generate a version 7 UUID in the requested representation.

        Returns
        -------
        str
            Version 7 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid7``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid7(self, cast_to: None) -> UUID:
        """Generate a version 7 UUID in the requested representation.

        Parameters
        ----------
        cast_to : None
            UUID conversion function. None keeps the UUID object.

        Returns
        -------
        UUID
            Version 7 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid7``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid7(self, cast_to: Callable[[UUID], str]) -> str:
        """Generate a version 7 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], str]
            UUID conversion function. None keeps the UUID object.

        Returns
        -------
        str
            Version 7 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid7``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid7(self, cast_to: Callable[[UUID], bytes]) -> bytes:
        """Generate a version 7 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], bytes]
            UUID conversion function. None keeps the UUID object.

        Returns
        -------
        bytes
            Version 7 UUID converted to the selected representation.

        Notes
        -----
        Faker formatter: ``uuid7``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def xml(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
    ) -> str:
        """Serialize generated records as XML.

        Parameters
        ----------
        nb_elements : int, optional
            Number of elements for dictionary.
        variable_nb_elements : bool, optional
            Is use variable number of elements for dictionary.
        value_types : list[type] or tuple[type, ...] or None, optional
            Type of dictionary values.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.

        Returns
        -------
        str
            XML document containing the generated records.

        Notes
        -----
        Faker formatter: ``xml``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zip(
        self,
        uncompressed_size: int = ...,
        num_files: int = ...,
        min_file_size: int = ...,
        compression: str | None = ...,
    ) -> bytes:
        """Build a ZIP archive with generated file contents.

        Parameters
        ----------
        uncompressed_size : int, optional
            Target size in bytes before compression.
        num_files : int, optional
            Number of files to include in the generated archive.
        min_file_size : int, optional
            Minimum size of an individual archive member in bytes.
        compression : str or None, optional
            Compression method used to write the archive.

        Returns
        -------
        bytes
            ZIP archive bytes containing the generated files.

        Notes
        -----
        Faker formatter: ``zip``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportDates(self, birthday: datetime.date = ...) -> tuple[str, str, str]:
        """Generate passport dates.

        Parameters
        ----------
        birthday : date, optional
            Date of birth used to calculate passport validity dates.

        Returns
        -------
        tuple[str, str, str]
            Formatted birth, issue and expiration dates.

        Notes
        -----
        Faker formatter: ``passport_dates``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportDob(self) -> datetime.date:
        """Generate a birth date for a passport holder.

        Returns
        -------
        date
            Birth date for the passport holder.

        Notes
        -----
        Faker formatter: ``passport_dob``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportFull(self) -> str:
        """Generate a complete set of passport details.

        Returns
        -------
        str
            Formatted details for a generated passport holder.

        Notes
        -----
        Faker formatter: ``passport_full``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportGender(self, seed: int = ...) -> Literal["M", "F", "X"]:
        """Generate a passport gender.

        Parameters
        ----------
        seed : int, optional
            Input used to select the passport gender marker.

        Returns
        -------
        Literal['M', 'F', 'X']
            Gender marker used in the passport record.

        Notes
        -----
        Faker formatter: ``passport_gender``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportNumber(self) -> str:
        """Generate a passport number.

        Returns
        -------
        str
            Passport number in the applicable issuing format.

        Notes
        -----
        Faker formatter: ``passport_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportOwner(
        self,
        gender: Literal["M", "F", "X"] = ...,
    ) -> tuple[str, str]:
        """Select a name for a passport holder.

        Parameters
        ----------
        gender : Literal['M', 'F', 'X'], optional
            Gender category used to select the name.

        Returns
        -------
        tuple[str, str]
            Name components for the passport holder.

        Notes
        -----
        Faker formatter: ``passport_owner``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstName(self) -> str:
        """Generate a localized first name.

        Returns
        -------
        str
            Given name selected from the active locale.

        Notes
        -----
        Faker formatter: ``first_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemale(self) -> str:
        """Generate a first name from the locale's female name data.

        Returns
        -------
        str
            Given name selected from the female name data.

        Notes
        -----
        Faker formatter: ``first_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMale(self) -> str:
        """Generate a first name from the locale's male name data.

        Returns
        -------
        str
            Given name selected from the male name data.

        Notes
        -----
        Faker formatter: ``first_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameNonbinary(self) -> str:
        """Generate a first name from the locale's nonbinary data.

        Returns
        -------
        str
            Given name selected from the nonbinary name data.

        Notes
        -----
        Faker formatter: ``first_name_nonbinary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def languageName(self) -> str:
        """Generate a language name.

        Returns
        -------
        str
            Language name in the selected locale.

        Notes
        -----
        Faker formatter: ``language_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastName(self) -> str:
        """Generate a localized last name.

        Returns
        -------
        str
            Family name selected from the active locale.

        Notes
        -----
        Faker formatter: ``last_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameFemale(self) -> str:
        """Generate a female family name.

        Returns
        -------
        str
            Family name drawn from the female locale data.

        Notes
        -----
        Faker formatter: ``last_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameMale(self) -> str:
        """Generate a male family name.

        Returns
        -------
        str
            Family name drawn from the male locale data.

        Notes
        -----
        Faker formatter: ``last_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameNonbinary(self) -> str:
        """Generate a nonbinary family name.

        Returns
        -------
        str
            Family name drawn from the nonbinary locale data.

        Notes
        -----
        Faker formatter: ``last_name_nonbinary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def name(self) -> str:
        """Generate a localized full name.

        Returns
        -------
        str
            Full name in the naming order of the selected locale.

        Notes
        -----
        Faker formatter: ``name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nameFemale(self) -> str:
        """Generate a female name.

        Returns
        -------
        str
            Full name drawn from the female locale data.

        Notes
        -----
        Faker formatter: ``name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nameMale(self) -> str:
        """Generate a male name.

        Returns
        -------
        str
            Full name drawn from the male locale data.

        Notes
        -----
        Faker formatter: ``name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nameNonbinary(self) -> str:
        """Generate a nonbinary name.

        Returns
        -------
        str
            Full name drawn from the nonbinary locale data.

        Notes
        -----
        Faker formatter: ``name_nonbinary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def prefix(self) -> str:
        """Generate a prefix.

        Returns
        -------
        str
            Prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def prefixFemale(self) -> str:
        """Generate a female prefix.

        Returns
        -------
        str
            Name prefix drawn from the female locale data.

        Notes
        -----
        Faker formatter: ``prefix_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def prefixMale(self) -> str:
        """Generate a male prefix.

        Returns
        -------
        str
            Name prefix drawn from the male locale data.

        Notes
        -----
        Faker formatter: ``prefix_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def prefixNonbinary(self) -> str:
        """Generate a nonbinary prefix.

        Returns
        -------
        str
            Name prefix drawn from the nonbinary locale data.

        Notes
        -----
        Faker formatter: ``prefix_nonbinary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def suffix(self) -> str:
        """Generate a suffix.

        Returns
        -------
        str
            Suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def suffixFemale(self) -> str:
        """Generate a female suffix.

        Returns
        -------
        str
            Name suffix drawn from the female locale data.

        Notes
        -----
        Faker formatter: ``suffix_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def suffixMale(self) -> str:
        """Generate a male suffix.

        Returns
        -------
        str
            Name suffix drawn from the male locale data.

        Notes
        -----
        Faker formatter: ``suffix_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def suffixNonbinary(self) -> str:
        """Generate a nonbinary suffix.

        Returns
        -------
        str
            Name suffix drawn from the nonbinary locale data.

        Notes
        -----
        Faker formatter: ``suffix_nonbinary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def countryCallingCode(self) -> str:
        """Select an international dialing prefix.

        Returns
        -------
        str
            International dialing prefix including the country code.

        Notes
        -----
        Faker formatter: ``country_calling_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def msisdn(self) -> str:
        """Generate a mobile subscriber number.

        Returns
        -------
        str
            Mobile subscriber number formatted as digits.

        Notes
        -----
        Faker formatter: ``msisdn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def phoneNumber(self) -> str:
        """Generate a phone number formatted for the configured locale.

        Returns
        -------
        str
            Phone number in the local dialing format.

        Notes
        -----
        Faker formatter: ``phone_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def profile(
        self,
        fields: list[str] | None = ...,
        sex: Literal["M", "F", "X"] | None = ...,
    ) -> dict[str, str | tuple[Decimal, Decimal] | list[str] | datetime.date]:
        """Generate a profile.

        Parameters
        ----------
        fields : list[str] or None, optional
            Profile field names to include in the result.
        sex : Literal['M', 'F', 'X'] or None, optional
            Sex category used when generating the record.

        Returns
        -------
        dict
            Profile fields selected from a generated identity.

        Notes
        -----
        Faker formatter: ``profile``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def simpleProfile(
        self,
        sex: Literal["M", "F", "X"] | None = ...,
    ) -> dict[str, str | datetime.date | Literal["M", "F", "X"]]:
        """Generate a simple profile.

        Parameters
        ----------
        sex : Literal['M', 'F', 'X'] or None, optional
            Sex category used when generating the record.

        Returns
        -------
        dict[str, str or date or Literal['M', 'F', 'X']]
            Basic identity and contact details.

        Notes
        -----
        Faker formatter: ``simple_profile``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def enum(self, enum_cls: type[TEnum]) -> TEnum:
        """Select a random member of the supplied enum class.

        Parameters
        ----------
        enum_cls : type[TEnum]
            The `Enum` type to produce the value for.

        Returns
        -------
        TEnum
            Member of the supplied enumeration.

        Notes
        -----
        Faker formatter: ``enum``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pybool(self, truth_probability: int = ...) -> bool:
        """Generate a boolean with the requested probability of being true.

        Parameters
        ----------
        truth_probability : int, optional
            Probability of generating a `True` value. Must be between `0` and `100`
            inclusive'.

        Returns
        -------
        bool
            Boolean sampled with the specified truth probability.

        Raises
        ------
        ValueError
            If invalid `truth_probability` is provided.

        Notes
        -----
        Faker formatter: ``pybool``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pydecimal(
        self,
        left_digits: int | None = ...,
        right_digits: int | None = ...,
        positive: bool | None = ...,
        min_value: float | int | Decimal | None = ...,
        max_value: float | int | Decimal | None = ...,
    ) -> Decimal:
        """Generate a decimal within the requested digit and value limits.

        Parameters
        ----------
        left_digits : int or None, optional
            Maximum number of digits before the decimal separator.
        right_digits : int or None, optional
            Maximum number of digits after the decimal separator.
        positive : bool or None, optional
            Restrict the generated number to positive values when True.
        min_value : float or int or Decimal or None, optional
            Lower numeric bound interpreted by the native provider.
        max_value : float or int or Decimal or None, optional
            Upper numeric bound interpreted by the native provider.

        Returns
        -------
        Decimal
            Decimal value with the selected precision and bounds.

        Notes
        -----
        Faker formatter: ``pydecimal``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pydict(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
    ) -> dict[Any, Any]:
        """Generate a Python dictionary with the selected constraints.

        Parameters
        ----------
        nb_elements : int, optional
            Number of elements for dictionary.
        variable_nb_elements : bool, optional
            Is use variable number of elements for dictionary.
        value_types : list[type] or tuple[type, ...] or None, optional
            Type of dictionary values.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.

        Returns
        -------
        dict[Any, Any]
            Dictionary containing the requested value types.

        Notes
        -----
        Faker formatter: ``pydict``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pyfloat(
        self,
        left_digits: int | None = ...,
        right_digits: int | None = ...,
        positive: bool | None = ...,
        min_value: float | int | None = ...,
        max_value: float | int | None = ...,
    ) -> float:
        """Generate a float within the requested digit and value limits.

        Parameters
        ----------
        left_digits : int or None, optional
            Maximum number of digits before the decimal separator.
        right_digits : int or None, optional
            Maximum number of digits after the decimal separator.
        positive : bool or None, optional
            Restrict the generated number to positive values when True.
        min_value : float or int or None, optional
            Lower numeric bound interpreted by the native provider.
        max_value : float or int or None, optional
            Upper numeric bound interpreted by the native provider.

        Returns
        -------
        float
            Floating-point value within the requested limits.

        Notes
        -----
        Faker formatter: ``pyfloat``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pyint(
        self,
        min_value: int = ...,
        max_value: int = ...,
        step: int = ...,
    ) -> int:
        """Generate an integer within the requested interval and step.

        Parameters
        ----------
        min_value : int, optional
            Lower numeric bound interpreted by the native provider.
        max_value : int, optional
            Upper numeric bound interpreted by the native provider.
        step : int, optional
            Distance between eligible integers within the requested interval.

        Returns
        -------
        int
            Integer sampled from the requested range.

        Notes
        -----
        Faker formatter: ``pyint``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pyiterable(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
    ) -> Iterable[Any]:
        """Generate an iterable with the selected constraints.

        Parameters
        ----------
        nb_elements : int, optional
            Requested number of elements before any size variation.
        variable_nb_elements : bool, optional
            Vary the number of elements around nb_elements.
        value_types : list[type] or tuple[type, ...] or None, optional
            Value types eligible for generated container contents.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.

        Returns
        -------
        Iterable[Any]
            Iterable populated with the selected element types.

        Notes
        -----
        Faker formatter: ``pyiterable``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pylist(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
    ) -> list[Any]:
        """Generate a Python list with the selected constraints.

        Parameters
        ----------
        nb_elements : int, optional
            Requested number of elements before any size variation.
        variable_nb_elements : bool, optional
            Vary the number of elements around nb_elements.
        value_types : list[type] or tuple[type, ...] or None, optional
            Value types eligible for generated container contents.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.

        Returns
        -------
        list[Any]
            List containing values of the selected types.

        Notes
        -----
        Faker formatter: ``pylist``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pyobject(
        self,
        object_type: type[
            bool | str | float | int | tuple | set | list | Iterable | dict
        ]
        | None = ...,
    ) -> bool | str | float | int | tuple | set | list | Iterable | dict | None:
        """Generate a Python object of the selected type.

        Parameters
        ----------
        object_type : type or None, optional
            The type of the object to generate.

        Returns
        -------
        bool or str or float or int or tuple or set or list or Iterable or dict or None
            Value of the requested Python type.

        Raises
        ------
        ValueError
            if the object type passed is not supported

        Notes
        -----
        Faker formatter: ``pyobject``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pyset(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
    ) -> set[Any]:
        """Generate a Python set with the selected constraints.

        Parameters
        ----------
        nb_elements : int, optional
            Requested number of elements before any size variation.
        variable_nb_elements : bool, optional
            Vary the number of elements around nb_elements.
        value_types : list[type] or tuple[type, ...] or None, optional
            Value types eligible for generated container contents.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.

        Returns
        -------
        set[Any]
            Set of distinct generated values.

        Notes
        -----
        Faker formatter: ``pyset``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pystr(
        self,
        min_chars: int | None = ...,
        max_chars: int = ...,
        prefix: str = ...,
        suffix: str = ...,
    ) -> str:
        """Generate a string with the selected constraints.

        Parameters
        ----------
        min_chars : int or None, optional
            Minimum length of the random part.
        max_chars : int, optional
            Maximum length of the random part.
        prefix : str, optional
            An optional prefix to prepend to the random string.
        suffix : str, optional
            An optional suffix to append to the random string.

        Returns
        -------
        str
            String within the specified length limits.

        Notes
        -----
        Faker formatter: ``pystr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pystrFormat(self, string_format: str = ..., letters: str = ...) -> str:
        """Populate a string pattern with generated values.

        Parameters
        ----------
        string_format : str, optional
            Pattern containing placeholders for the generated string.
        letters : str, optional
            Character population used for alphabetic placeholders.

        Returns
        -------
        str
            String matching the supplied placeholder pattern.

        Notes
        -----
        Faker formatter: ``pystr_format``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pystruct(
        self,
        count: int = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
    ) -> tuple[list, dict, dict]:
        """Build a nested collection of generated Python values.

        Parameters
        ----------
        count : int, optional
            Number of records to generate.
        value_types : list[type] or tuple[type, ...] or None, optional
            Value types eligible for generated container contents.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.

        Returns
        -------
        tuple[list, dict, dict]
            A list and two dictionaries containing generated objects.

        Notes
        -----
        Faker formatter: ``pystruct``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pytuple(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
    ) -> tuple[Any, ...]:
        """Generate a tuple with the selected constraints.

        Parameters
        ----------
        nb_elements : int, optional
            Requested number of elements before any size variation.
        variable_nb_elements : bool, optional
            Vary the number of elements around nb_elements.
        value_types : list[type] or tuple[type, ...] or None, optional
            Value types eligible for generated container contents.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.

        Returns
        -------
        tuple[Any, ...]
            Tuple populated with the requested element types.

        Notes
        -----
        Faker formatter: ``pytuple``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sbn9(self, separator: str = ...) -> str:
        """Generate a sbn9.

        Parameters
        ----------
        separator : str, optional
            Separator used to format the generated identifier.

        Returns
        -------
        str
            Nine-character standard book number.

        Notes
        -----
        Faker formatter: ``sbn9``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ein(self) -> str:
        """Generate a sample EIN.

        Returns
        -------
        str
            Formatted employer identification number.

        Notes
        -----
        Faker formatter: ``ein``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def invalidSsn(self) -> str:
        """Generate an invalid SSN.

        Returns
        -------
        str
            A deliberately invalid social security number.

        Notes
        -----
        Faker formatter: ``invalid_ssn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def itin(self) -> str:
        """Generate a sample ITIN.

        Returns
        -------
        str
            Individual taxpayer identification number.

        Notes
        -----
        Faker formatter: ``itin``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ssn(self, taxpayer_identification_number_type: str = ...) -> str:
        """Generate a sample SSN.

        Parameters
        ----------
        taxpayer_identification_number_type : str, optional
            Category of taxpayer identifier to generate.

        Returns
        -------
        str
            Personal identification number formatted for the selected locale.

        Notes
        -----
        Faker formatter: ``ssn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def androidPlatformToken(self) -> str:
        """Generate an Android platform token.

        Returns
        -------
        str
            Android platform token for a user-agent header.

        Notes
        -----
        Faker formatter: ``android_platform_token``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def chrome(
        self,
        version_from: int = ...,
        version_to: int = ...,
        build_from: int = ...,
        build_to: int = ...,
    ) -> str:
        """Generate a Chrome user-agent string.

        Parameters
        ----------
        version_from : int, optional
            Lowest eligible browser version.
        version_to : int, optional
            Highest eligible browser version.
        build_from : int, optional
            Lowest eligible browser build.
        build_to : int, optional
            Highest eligible browser build.

        Returns
        -------
        str
            User-agent string for the selected browser family.

        Notes
        -----
        Faker formatter: ``chrome``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firefox(self) -> str:
        """Generate a Firefox user-agent string.

        Returns
        -------
        str
            User-agent string for the selected browser family.

        Notes
        -----
        Faker formatter: ``firefox``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def internetExplorer(self) -> str:
        """Generate an Internet Explorer user-agent string.

        Returns
        -------
        str
            User-agent string for the selected browser family.

        Notes
        -----
        Faker formatter: ``internet_explorer``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def iosPlatformToken(self) -> str:
        """Generate an iOS platform token.

        Returns
        -------
        str
            IOS platform token for a user-agent header.

        Notes
        -----
        Faker formatter: ``ios_platform_token``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def linuxPlatformToken(self) -> str:
        """Generate a Linux platform token.

        Returns
        -------
        str
            Linux platform token for a user-agent header.

        Notes
        -----
        Faker formatter: ``linux_platform_token``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def linuxProcessor(self) -> str:
        """Generate a Linux processor.

        Returns
        -------
        str
            Processor description for a Linux user-agent string.

        Notes
        -----
        Faker formatter: ``linux_processor``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def macPlatformToken(self) -> str:
        """Build a macOS platform token for a user agent.

        Returns
        -------
        str
            MacOS platform token for a user-agent header.

        Notes
        -----
        Faker formatter: ``mac_platform_token``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def macProcessor(self) -> str:
        """Choose a macOS processor description.

        Returns
        -------
        str
            Processor description for a macOS user-agent string.

        Notes
        -----
        Faker formatter: ``mac_processor``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def opera(self) -> str:
        """Generate an Opera user-agent string.

        Returns
        -------
        str
            User-agent string for the selected browser family.

        Notes
        -----
        Faker formatter: ``opera``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def safari(self) -> str:
        """Generate a Safari user-agent string.

        Returns
        -------
        str
            User-agent string for the selected browser family.

        Notes
        -----
        Faker formatter: ``safari``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def userAgent(self) -> str:
        """Build a browser user-agent string.

        Returns
        -------
        str
            Browser identity string formatted for HTTP requests.

        Notes
        -----
        Faker formatter: ``user_agent``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def windowsPlatformToken(self) -> str:
        """Generate a Windows platform token.

        Returns
        -------
        str
            Windows platform token for a user-agent header.

        Notes
        -----
        Faker formatter: ``windows_platform_token``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def basicPhoneNumber(self) -> str:
        """Generate a basic phone number.

        Returns
        -------
        str
            Basic phone number for the configured locale.

        Notes
        -----
        Faker formatter: ``basic_phone_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def areaCode(self) -> str:
        """Generate an area code.

        Returns
        -------
        str
            Area code for the configured locale.

        Notes
        -----
        Faker formatter: ``area_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cellphoneNumber(self) -> str:
        """Generate a cellphone number.

        Returns
        -------
        str
            Cellphone number for the configured locale.

        Notes
        -----
        Faker formatter: ``cellphone_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cellphoneProviderCode(self) -> str:
        """Generate a cellphone provider code.

        Returns
        -------
        str
            Cellphone provider code for the configured locale.

        Notes
        -----
        Faker formatter: ``cellphone_provider_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def servicePhoneNumber(self) -> str:
        """Generate a service phone number.

        Returns
        -------
        str
            Service phone number for the configured locale.

        Notes
        -----
        Faker formatter: ``service_phone_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def telephoneNumber(self) -> str:
        """Generate a telephone number.

        Returns
        -------
        str
            Telephone number for the configured locale.

        Notes
        -----
        Faker formatter: ``telephone_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def telephoneProviderCode(self) -> str:
        """Generate a telephone provider code.

        Returns
        -------
        str
            Telephone provider code for the configured locale.

        Notes
        -----
        Faker formatter: ``telephone_provider_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tollNumber(self) -> str:
        """Generate a toll number.

        Returns
        -------
        str
            Toll number for the configured locale.

        Notes
        -----
        Faker formatter: ``toll_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefix(self) -> str:
        """Generate a street prefix.

        Returns
        -------
        str
            Street prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def wilaya(self) -> str:
        """Generate a wilaya.

        Returns
        -------
        str
            Wilaya for the configured locale.

        Notes
        -----
        Faker formatter: ``wilaya``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def catchPhraseAttribute(self) -> str:
        """Generate a catch phrase attribute.

        Returns
        -------
        str
            Catch phrase attribute for the configured locale.

        Notes
        -----
        Faker formatter: ``catch_phrase_attribute``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def catchPhraseNoun(self) -> str:
        """Generate a catch phrase noun.

        Returns
        -------
        str
            Catch phrase noun for the configured locale.

        Notes
        -----
        Faker formatter: ``catch_phrase_noun``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def catchPhraseVerb(self) -> str:
        """Generate a catch phrase verb.

        Returns
        -------
        str
            Catch phrase verb for the configured locale.

        Notes
        -----
        Faker formatter: ``catch_phrase_verb``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mobileOperator(self) -> str:
        """Generate a mobile operator.

        Returns
        -------
        str
            Name of a local mobile phone operator.

        Notes
        -----
        Faker formatter: ``mobile_operator``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def initials(self) -> str:
        """Generate initials.

        Returns
        -------
        str
            Initials for the configured locale.

        Notes
        -----
        Faker formatter: ``initials``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def operatorId(self) -> str:
        """Generate an operator ID.

        Returns
        -------
        str
            Operator ID for the configured locale.

        Notes
        -----
        Faker formatter: ``operator_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def district(self) -> str:
        """Generate a district.

        Returns
        -------
        str
            District for the configured locale.

        Notes
        -----
        Faker formatter: ``district``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def providerCode(self) -> str:
        """Generate a provider code.

        Returns
        -------
        str
            Provider code for the configured locale.

        Notes
        -----
        Faker formatter: ``provider_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateAr(self) -> str:
        """Generate a license plate in Arabic.

        Returns
        -------
        str
            License plate in Arabic for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_ar``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateEn(self) -> str:
        """Generate a license plate in English.

        Returns
        -------
        str
            License plate in English for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_en``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def districtSuffix(self) -> str:
        """Generate a district suffix.

        Returns
        -------
        str
            District suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``district_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def houseNumber(self) -> str:
        """Generate a house number.

        Returns
        -------
        str
            House number for the configured locale.

        Notes
        -----
        Faker formatter: ``house_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def settlement(self) -> str:
        """Generate a settlement.

        Returns
        -------
        str
            Settlement for the configured locale.

        Notes
        -----
        Faker formatter: ``settlement``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def settlementSuffix(self) -> str:
        """Generate a settlement suffix.

        Returns
        -------
        str
            Settlement suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``settlement_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def street(self) -> str:
        """Generate a street.

        Returns
        -------
        str
            Street for the configured locale.

        Notes
        -----
        Faker formatter: ``street``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def village(self) -> str:
        """Generate a village.

        Returns
        -------
        str
            Village for the configured locale.

        Notes
        -----
        Faker formatter: ``village``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def villageSuffix(self) -> str:
        """Generate a village suffix.

        Returns
        -------
        str
            Village suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``village_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def largeCompany(self) -> str:
        """Generate a large company.

        Returns
        -------
        str
            Large company for the configured locale.

        Notes
        -----
        Faker formatter: ``large_company``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameUniqueToFemale(self) -> str:
        """Choose a family name specific to female records.

        Returns
        -------
        str
            Female-specific family name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_name_unique_to_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameUniqueToMale(self) -> str:
        """Choose a family name specific to male records.

        Returns
        -------
        str
            Male-specific family name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_name_unique_to_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameUnisex(self) -> str:
        """Generate a unisex family name.

        Returns
        -------
        str
            Unisex family name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_name_unisex``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def landlineNumber(self) -> str:
        """Generate a landline number.

        Returns
        -------
        str
            Landline number for the configured locale.

        Notes
        -----
        Faker formatter: ``landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def startDigit(self) -> str:
        """Generate a start digit.

        Returns
        -------
        str
            Start digit for the configured locale.

        Notes
        -----
        Faker formatter: ``start_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vatId(self) -> str:
        """Generate a sample VAT ID.

        Returns
        -------
        str
            A random Bulgarian VAT ID.

        Notes
        -----
        Faker formatter: ``vat_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def areaName(self) -> str:
        """Generate an area name.

        Returns
        -------
        str
            Area name for the configured locale.

        Notes
        -----
        Faker formatter: ``area_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingName(self) -> str:
        """Generate a building name.

        Returns
        -------
        str
            Building name for the configured locale.

        Notes
        -----
        Faker formatter: ``building_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def town(self) -> str:
        """Generate a town.

        Returns
        -------
        str
            Town for the configured locale.

        Notes
        -----
        Faker formatter: ``town``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityName(self) -> str:
        """Generate a city name.

        Returns
        -------
        str
            City name for the configured locale.

        Notes
        -----
        Faker formatter: ``city_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vehicleCategoryLetter(self) -> str:
        """Generate a vehicle category letter.

        Returns
        -------
        str
            Vehicle category letter for the configured locale.

        Notes
        -----
        Faker formatter: ``vehicle_category_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vehicleCategoryNumber(self) -> str:
        """Generate a vehicle category number.

        Returns
        -------
        str
            Vehicle category number for the configured locale.

        Notes
        -----
        Faker formatter: ``vehicle_category_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vehicleSerialNumber(self) -> str:
        """Generate a vehicle serial number.

        Returns
        -------
        str
            Vehicle serial number for the configured locale.

        Notes
        -----
        Faker formatter: ``vehicle_serial_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleCommon(self) -> str:
        """Generate a common female given name.

        Returns
        -------
        str
            Common female given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_female_common``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleHinduism(self) -> str:
        """Generate a Hindu female given name.

        Returns
        -------
        str
            Hindu female given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_female_hinduism``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleIslamic(self) -> str:
        """Generate an Islamic female given name.

        Returns
        -------
        str
            Islamic female given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_female_islamic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleCommon(self) -> str:
        """Generate a common male given name.

        Returns
        -------
        str
            Common male given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_male_common``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleHinduism(self) -> str:
        """Generate a Hindu male given name.

        Returns
        -------
        str
            Hindu male given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_male_hinduism``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleIslamic(self) -> str:
        """Generate an Islamic male given name.

        Returns
        -------
        str
            Islamic male given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_male_islamic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameCommon(self) -> str:
        """Generate a common family name.

        Returns
        -------
        str
            Common family name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_name_common``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameFemaleIslamic(self) -> str:
        """Generate a female Islamic family name.

        Returns
        -------
        str
            Female Islamic family name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_name_female_islamic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameHinduism(self) -> str:
        """Generate a Hindu family name.

        Returns
        -------
        str
            Hindu family name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_name_hinduism``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameIslamic(self) -> str:
        """Generate an Islamic family name.

        Returns
        -------
        str
            Islamic family name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_name_islamic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityWithPostcode(self) -> str:
        """Generate a city with postal code.

        Returns
        -------
        str
            City with postal code for the configured locale.

        Notes
        -----
        Faker formatter: ``city_with_postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetSuffixLong(self) -> str:
        """Generate a full street suffix.

        Returns
        -------
        str
            Full street suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_suffix_long``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetSuffixShort(self) -> str:
        """Generate a short street suffix.

        Returns
        -------
        str
            Short street suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_suffix_short``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def birthNumber(self) -> str:
        """Generate a birth number.

        Returns
        -------
        str
            Birth number for the configured locale.

        Notes
        -----
        Faker formatter: ``birth_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dkStreetName(self) -> str:
        """Generate a dk street name.

        Returns
        -------
        str
            Dk street name for the configured locale.

        Notes
        -----
        Faker formatter: ``dk_street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localLatitude(self) -> Decimal:
        """Generate a latitude.

        Returns
        -------
        Decimal
            Latitude for the configured locale.

        Notes
        -----
        Faker formatter: ``local_latitude``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localLongitude(self) -> Decimal:
        """Generate a longitude.

        Returns
        -------
        Decimal
            Longitude for the configured locale.

        Notes
        -----
        Faker formatter: ``local_longitude``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def academicPrefix(self) -> str:
        """Generate an academic prefix.

        Returns
        -------
        str
            Academic prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``academic_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def academicSuffix(self) -> str:
        """Generate an academic suffix.

        Returns
        -------
        str
            Academic suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``academic_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dialingCode(self) -> str:
        """Generate a dialing code.

        Returns
        -------
        str
            Dialing code for the configured locale.

        Notes
        -----
        Faker formatter: ``dialing_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def canton(self) -> tuple[str, str]:
        """Select a Swiss canton and its abbreviation.

        Returns
        -------
        tuple[str, str]
            Swiss canton abbreviation and name.

        Notes
        -----
        Faker formatter: ``canton``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cantonCode(self) -> str:
        """Generate a canton code.

        Returns
        -------
        str
            Canton code for the configured locale.

        Notes
        -----
        Faker formatter: ``canton_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cantonName(self) -> str:
        """Generate a canton name.

        Returns
        -------
        str
            Canton name for the configured locale.

        Notes
        -----
        Faker formatter: ``canton_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def landlineCode(self) -> str:
        """Generate a landline code.

        Returns
        -------
        str
            Landline code for the configured locale.

        Notes
        -----
        Faker formatter: ``landline_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def civilStatus(self) -> tuple[str, str]:
        """Generate a civil status.

        Returns
        -------
        tuple[str, str]
            Civil status for the configured locale.

        Notes
        -----
        Faker formatter: ``civil_status``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def civilStatusCode(self) -> str:
        """Generate a civil status code.

        Returns
        -------
        str
            Civil status code for the configured locale.

        Notes
        -----
        Faker formatter: ``civil_status_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def civilStatusName(self) -> str:
        """Generate a civil status name.

        Returns
        -------
        str
            Civil status name for the configured locale.

        Notes
        -----
        Faker formatter: ``civil_status_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kvnr(self) -> str:
        """Generate a kvnr.

        Returns
        -------
        str
            A random health insurance number.

        Notes
        -----
        Faker formatter: ``kvnr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rvnr(self, birthdate: datetime.date | None = ...) -> str:
        """Generate a sample RVNR.

        Parameters
        ----------
        birthdate : date or None, optional
            Birth date encoded in the insurance number.

        Returns
        -------
        str
            A valid German pension insurance number.

        Notes
        -----
        Faker formatter: ``rvnr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lineAddress(self) -> str:
        """Generate a line address.

        Returns
        -------
        str
            Line address for the configured locale.

        Notes
        -----
        Faker formatter: ``line_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def region(self) -> str:
        """Generate a region.

        Returns
        -------
        str
            Region for the configured locale.

        Notes
        -----
        Faker formatter: ``region``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixLong(self) -> str:
        """Generate a full street prefix.

        Returns
        -------
        str
            Full street prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_prefix_long``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixShort(self) -> str:
        """Generate a short street prefix.

        Returns
        -------
        str
            Short street prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_prefix_short``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def policeId(self) -> str:
        """Generate a police ID.

        Returns
        -------
        str
            A random Greek identity card number.

        Notes
        -----
        Faker formatter: ``police_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tin(self) -> str:
        """Generate a tin.

        Returns
        -------
        str
            A random Greek personal TIN.

        Notes
        -----
        Faker formatter: ``tin``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalCodeLetter(self) -> str:
        """Generate a postal code letter.

        Returns
        -------
        str
            Postal code letter for the configured locale.

        Notes
        -----
        Faker formatter: ``postal_code_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalcodeInProvince(self, province_abbr: str | None = ...) -> str:
        """Generate a postal code in a province.

        Parameters
        ----------
        province_abbr : str or None, optional
            Province abbreviation used to select a postal code.

        Returns
        -------
        str
            Postal code assigned to the requested province.

        Notes
        -----
        Faker formatter: ``postalcode_in_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcodeInProvince(self, province_abbr: str | None = ...) -> str:
        """Generate a postal code in a province.

        Parameters
        ----------
        province_abbr : str or None, optional
            Province abbreviation used to select a postal code.

        Returns
        -------
        str
            Postal code assigned to the requested province.

        Notes
        -----
        Faker formatter: ``postcode_in_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def province(self) -> str:
        """Generate a province.

        Returns
        -------
        str
            Province for the configured locale.

        Notes
        -----
        Faker formatter: ``province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provinceAbbr(self) -> str:
        """Generate a province abbreviation.

        Returns
        -------
        str
            Province abbreviation for the configured locale.

        Notes
        -----
        Faker formatter: ``province_abbr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def county(self) -> str:
        """Generate a county.

        Returns
        -------
        str
            County for the configured locale.

        Notes
        -----
        Faker formatter: ``county``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pincodeInArmy(self) -> int:
        """Generate an army postal index number.

        Returns
        -------
        int
            Army postal index number for the configured locale.

        Notes
        -----
        Faker formatter: ``pincode_in_army``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pincodeInMilitary(self) -> int:
        """Generate a military postal index number.

        Returns
        -------
        int
            Military postal index number for the configured locale.

        Notes
        -----
        Faker formatter: ``pincode_in_military``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pincodeInState(
        self,
        state_abbr: str | None = ...,
        include_union_territories: bool = ...,
    ) -> int:
        """Generate a postal index number within a state.

        Parameters
        ----------
        state_abbr : str or None, optional
            State Abbr, defaults to None.
        include_union_territories : bool, optional
            Include Union Territories ?, defaults to False.

        Returns
        -------
        int
            Postal index number in the requested state.

        Raises
        ------
        ValueError
            If incorrect state abbr

        Notes
        -----
        Faker formatter: ``pincode_in_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcodeInArmy(self) -> int:
        """Generate a postal code in army.

        Returns
        -------
        int
            Postal code in army for the configured locale.

        Notes
        -----
        Faker formatter: ``postcode_in_army``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcodeInMilitary(self) -> int:
        """Generate a postal code in military.

        Returns
        -------
        int
            Postal code in military for the configured locale.

        Notes
        -----
        Faker formatter: ``postcode_in_military``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def unionTerritory(self) -> str:
        """Generate a union territory.

        Returns
        -------
        str
            Union territory for the configured locale.

        Notes
        -----
        Faker formatter: ``union_territory``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zipcodeInArmy(self) -> int:
        """Generate an army ZIP code.

        Returns
        -------
        int
            Army ZIP code for the configured locale.

        Notes
        -----
        Faker formatter: ``zipcode_in_army``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zipcodeInMilitary(self) -> int:
        """Generate a military ZIP code.

        Returns
        -------
        int
            Military ZIP code for the configured locale.

        Notes
        -----
        Faker formatter: ``zipcode_in_military``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bharatSeriesLicensePlate(self) -> str:
        """Generate a Bharat Series vehicle plate.

        Returns
        -------
        str
            Indian registration plate with a year and the BH marker.

        Notes
        -----
        Faker formatter: ``bharat_series_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def registrationNumber(self) -> str:
        """Generate an Indian vehicle registration number.

        Returns
        -------
        str
            Four-digit number from 0001 to 9999.

        Notes
        -----
        Faker formatter: ``registration_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rtoCode(self) -> str:
        """Generate an Indian transport district code.

        Returns
        -------
        str
            Two-digit regional transport office code.

        Notes
        -----
        Faker formatter: ``rto_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def seriesCode(self) -> str:
        """Generate a two-letter registration series.

        Returns
        -------
        str
            Pair of letters for an Indian vehicle plate.

        Notes
        -----
        Faker formatter: ``series_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def singleSeriesCode(self) -> str:
        """Generate a one-letter registration series.

        Returns
        -------
        str
            Single letter for an Indian vehicle plate.

        Notes
        -----
        Faker formatter: ``single_series_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def standardLicensePlate(self) -> str:
        """Generate a standard Indian license plate.

        Returns
        -------
        str
            State, transport district, series and registration number.

        Notes
        -----
        Faker formatter: ``standard_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def stateCode(self) -> str:
        """Generate an Indian state or union territory code.

        Returns
        -------
        str
            Two-letter vehicle registration prefix.

        Notes
        -----
        Faker formatter: ``state_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def aadhaarId(self) -> str:
        """Generate an aadhaar ID.

        Returns
        -------
        str
            Aadhaar ID for the configured locale.

        Notes
        -----
        Faker formatter: ``aadhaar_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def gstin(self) -> str:
        """Generate a sample GSTIN.

        Returns
        -------
        str
            GSTIN for the configured locale.

        Notes
        -----
        Faker formatter: ``gstin``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pan(self) -> str:
        """Generate a pan.

        Returns
        -------
        str
            Pan for the configured locale.

        Notes
        -----
        Faker formatter: ``pan``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingPrefix(self) -> str:
        """Generate a building prefix.

        Returns
        -------
        str
            Building prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``building_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityPrefixAbbr(self) -> str:
        """Generate a city prefix abbreviation.

        Returns
        -------
        str
            City prefix abbreviation for the configured locale.

        Notes
        -----
        Faker formatter: ``city_prefix_abbr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityState(self) -> str:
        """Generate a city and state combination.

        Returns
        -------
        str
            City and state combination for the configured locale.

        Notes
        -----
        Faker formatter: ``city_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rdNumber(self) -> str:
        """Generate a rd number.

        Returns
        -------
        str
            Rd number for the configured locale.

        Notes
        -----
        Faker formatter: ``rd_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def teReoEnding(self) -> str:
        """Generate te reo ending.

        Returns
        -------
        str
            Te reo ending for the configured locale.

        Notes
        -----
        Faker formatter: ``te_reo_ending``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def teReoFirst(self) -> str:
        """Generate a te reo first.

        Returns
        -------
        str
            Te reo first for the configured locale.

        Notes
        -----
        Faker formatter: ``te_reo_first``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def teReoPart(self) -> str:
        """Generate a te reo part.

        Returns
        -------
        str
            Te reo part for the configured locale.

        Notes
        -----
        Faker formatter: ``te_reo_part``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingNameSuffix(self) -> str:
        """Generate a building name suffix.

        Returns
        -------
        str
            Building name suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``building_name_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingUnitNumber(self) -> str:
        """Generate a building unit number.

        Returns
        -------
        str
            Building unit number for the configured locale.

        Notes
        -----
        Faker formatter: ``building_unit_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def floorNumber(self) -> str:
        """Generate a floor number.

        Returns
        -------
        str
            Floor number for the configured locale.

        Notes
        -----
        Faker formatter: ``floor_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def floorUnitNumber(self) -> str:
        """Generate a floor unit number.

        Returns
        -------
        str
            Floor unit number for the configured locale.

        Notes
        -----
        Faker formatter: ``floor_unit_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def luzonProvince(self) -> str:
        """Generate a luzon province.

        Returns
        -------
        str
            Luzon province for the configured locale.

        Notes
        -----
        Faker formatter: ``luzon_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def luzonProvinceAddress(self) -> str:
        """Generate a luzon province address.

        Returns
        -------
        str
            Luzon province address for the configured locale.

        Notes
        -----
        Faker formatter: ``luzon_province_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def luzonProvincePostcode(self) -> str:
        """Generate a luzon province postal code.

        Returns
        -------
        str
            Luzon province postal code for the configured locale.

        Notes
        -----
        Faker formatter: ``luzon_province_postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def metroManilaAddress(self) -> str:
        """Generate a metro manila address.

        Returns
        -------
        str
            Metro manila address for the configured locale.

        Notes
        -----
        Faker formatter: ``metro_manila_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def metroManilaLgu(self) -> str:
        """Generate a metro manila lgu.

        Returns
        -------
        str
            Metro manila lgu for the configured locale.

        Notes
        -----
        Faker formatter: ``metro_manila_lgu``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def metroManilaPostcode(self) -> str:
        """Generate a metro manila postal code.

        Returns
        -------
        str
            Metro manila postal code for the configured locale.

        Notes
        -----
        Faker formatter: ``metro_manila_postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mindanaoProvince(self) -> str:
        """Generate a mindanao province.

        Returns
        -------
        str
            Mindanao province for the configured locale.

        Notes
        -----
        Faker formatter: ``mindanao_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mindanaoProvinceAddress(self) -> str:
        """Generate a mindanao province address.

        Returns
        -------
        str
            Mindanao province address for the configured locale.

        Notes
        -----
        Faker formatter: ``mindanao_province_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mindanaoProvincePostcode(self) -> str:
        """Generate a mindanao province postal code.

        Returns
        -------
        str
            Mindanao province postal code for the configured locale.

        Notes
        -----
        Faker formatter: ``mindanao_province_postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ordinalFloorNumber(self) -> str:
        """Generate an ordinal floor number.

        Returns
        -------
        str
            Ordinal floor number for the configured locale.

        Notes
        -----
        Faker formatter: ``ordinal_floor_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ordinalStreetNumber(self) -> str:
        """Generate an ordinal street number.

        Returns
        -------
        str
            Ordinal street number for the configured locale.

        Notes
        -----
        Faker formatter: ``ordinal_street_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def partitionedBuildingNumber(self) -> str:
        """Generate a partitioned building number.

        Returns
        -------
        str
            Partitioned building number for the configured locale.

        Notes
        -----
        Faker formatter: ``partitioned_building_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provinceLgu(self) -> str:
        """Generate a province lgu.

        Returns
        -------
        str
            Province lgu for the configured locale.

        Notes
        -----
        Faker formatter: ``province_lgu``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def standaloneBuildingNumber(self) -> str:
        """Generate a standalone building number.

        Returns
        -------
        str
            Standalone building number for the configured locale.

        Notes
        -----
        Faker formatter: ``standalone_building_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subdivisionBlockNumber(self) -> str:
        """Generate a subdivision block number.

        Returns
        -------
        str
            Subdivision block number for the configured locale.

        Notes
        -----
        Faker formatter: ``subdivision_block_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subdivisionLotNumber(self) -> str:
        """Generate a subdivision lot number.

        Returns
        -------
        str
            Subdivision lot number for the configured locale.

        Notes
        -----
        Faker formatter: ``subdivision_lot_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subdivisionName(self) -> str:
        """Generate a subdivision name.

        Returns
        -------
        str
            Subdivision name for the configured locale.

        Notes
        -----
        Faker formatter: ``subdivision_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subdivisionNameSuffix(self) -> str:
        """Generate a subdivision name suffix.

        Returns
        -------
        str
            Subdivision name suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``subdivision_name_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subdivisionUnitNumber(self) -> str:
        """Generate a subdivision unit number.

        Returns
        -------
        str
            Subdivision unit number for the configured locale.

        Notes
        -----
        Faker formatter: ``subdivision_unit_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def visayasProvince(self) -> str:
        """Generate a visayas province.

        Returns
        -------
        str
            Visayas province for the configured locale.

        Notes
        -----
        Faker formatter: ``visayas_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def visayasProvinceAddress(self) -> str:
        """Generate a visayas province address.

        Returns
        -------
        str
            Visayas province address for the configured locale.

        Notes
        -----
        Faker formatter: ``visayas_province_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def visayasProvincePostcode(self) -> str:
        """Generate a visayas province postal code.

        Returns
        -------
        str
            Visayas province postal code for the configured locale.

        Notes
        -----
        Faker formatter: ``visayas_province_postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def automobileLicensePlate(self) -> str:
        """Generate an automobile license plate.

        Returns
        -------
        str
            Automobile license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``automobile_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def motorcycleLicensePlate(self) -> str:
        """Generate a motorcycle license plate.

        Returns
        -------
        str
            Motorcycle license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``motorcycle_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def protocolLicensePlate(self) -> str:
        """Generate a protocol license plate.

        Returns
        -------
        str
            Protocol license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``protocol_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyType(self) -> str:
        """Generate a company type.

        Returns
        -------
        str
            Company type for the configured locale.

        Notes
        -----
        Faker formatter: ``company_type``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomCompanyAcronym(self) -> str:
        """Generate a random company acronym.

        Returns
        -------
        str
            Random company acronym for the configured locale.

        Notes
        -----
        Faker formatter: ``random_company_acronym``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomCompanyAdjective(self) -> str:
        """Generate a random company adjective.

        Returns
        -------
        str
            Random company adjective for the configured locale.

        Notes
        -----
        Faker formatter: ``random_company_adjective``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomCompanyNounChain(self) -> str:
        """Generate a random company noun chain.

        Returns
        -------
        str
            Random company noun chain for the configured locale.

        Notes
        -----
        Faker formatter: ``random_company_noun_chain``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomCompanyProduct(self) -> str:
        """Generate a random company product.

        Returns
        -------
        str
            Random company product for the configured locale.

        Notes
        -----
        Faker formatter: ``random_company_product``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishParagraph(
        self,
        nb_sentences: int = ...,
        variable_nb_sentences: bool = ...,
    ) -> str:
        """Generate an English paragraph.

        Parameters
        ----------
        nb_sentences : int, optional
            Requested number of sentences before any size variation.
        variable_nb_sentences : bool, optional
            Vary the number of sentences around nb_sentences.

        Returns
        -------
        str
            English paragraph for the configured locale.

        Notes
        -----
        Faker formatter: ``english_paragraph``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishParagraphs(self, nb: int = ...) -> list[str]:
        """Generate English paragraphs.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.

        Returns
        -------
        list[str]
            English paragraphs for the configured locale.

        Notes
        -----
        Faker formatter: ``english_paragraphs``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishSentence(
        self,
        nb_words: int = ...,
        variable_nb_words: bool = ...,
    ) -> str:
        """Generate an English sentence.

        Parameters
        ----------
        nb_words : int, optional
            Requested number of words before any size variation.
        variable_nb_words : bool, optional
            Vary the number of words around nb_words.

        Returns
        -------
        str
            English sentence for the configured locale.

        Notes
        -----
        Faker formatter: ``english_sentence``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishSentences(self, nb: int = ...) -> list[str]:
        """Generate English sentences.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.

        Returns
        -------
        list[str]
            English sentences for the configured locale.

        Notes
        -----
        Faker formatter: ``english_sentences``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishText(self, max_nb_chars: int = ...) -> str:
        """Generate an English text.

        Parameters
        ----------
        max_nb_chars : int, optional
            Maximum length of the generated text, including whitespace.

        Returns
        -------
        str
            English text for the configured locale.

        Notes
        -----
        Faker formatter: ``english_text``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishTexts(
        self,
        nb_texts: int = ...,
        max_nb_chars: int = ...,
    ) -> list[str]:
        """Generate English passages.

        Parameters
        ----------
        nb_texts : int, optional
            Number of text blocks to generate.
        max_nb_chars : int, optional
            Maximum length of the generated text, including whitespace.

        Returns
        -------
        list[str]
            English passages for the configured locale.

        Notes
        -----
        Faker formatter: ``english_texts``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishWord(self) -> str:
        """Generate an English word.

        Returns
        -------
        str
            English word for the configured locale.

        Notes
        -----
        Faker formatter: ``english_word``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishWords(self, nb: int = ..., unique: bool = ...) -> list[str]:
        """Generate English words.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.
        unique : bool, optional
            Require distinct elements within the generated sample.

        Returns
        -------
        list[str]
            English words for the configured locale.

        Notes
        -----
        Faker formatter: ``english_words``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def gemstoneName(self) -> str:
        """Generate a gemstone name.

        Returns
        -------
        str
            Gemstone name for the configured locale.

        Notes
        -----
        Faker formatter: ``gemstone_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mountainName(self) -> str:
        """Generate a mountain name.

        Returns
        -------
        str
            Mountain name for the configured locale.

        Notes
        -----
        Faker formatter: ``mountain_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plantName(self) -> str:
        """Generate a plant name.

        Returns
        -------
        str
            Plant name for the configured locale.

        Notes
        -----
        Faker formatter: ``plant_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomObjectName(self) -> str:
        """Generate a random object name.

        Returns
        -------
        str
            Random object name for the configured locale.

        Notes
        -----
        Faker formatter: ``random_object_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def spaceObjectName(self) -> str:
        """Generate a space object name.

        Returns
        -------
        str
            Space object name for the configured locale.

        Notes
        -----
        Faker formatter: ``space_object_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def area2LandlineNumber(self) -> str:
        """Generate an area2 landline number.

        Returns
        -------
        str
            Area2 landline number for the configured locale.

        Notes
        -----
        Faker formatter: ``area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bayantelArea2LandlineNumber(self) -> str:
        """Generate a bayantel area2 landline number.

        Returns
        -------
        str
            Bayantel area2 landline number for the configured locale.

        Notes
        -----
        Faker formatter: ``bayantel_area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bayantelLandlineIdentifier(self) -> str:
        """Generate a bayantel landline identifier.

        Returns
        -------
        str
            Bayantel landline identifier for the configured locale.

        Notes
        -----
        Faker formatter: ``bayantel_landline_identifier``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def globeArea2LandlineNumber(self) -> str:
        """Generate a globe area2 landline number.

        Returns
        -------
        str
            Globe area2 landline number for the configured locale.

        Notes
        -----
        Faker formatter: ``globe_area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def globeMobileNumber(self) -> str:
        """Generate a globe mobile number.

        Returns
        -------
        str
            Globe mobile number for the configured locale.

        Notes
        -----
        Faker formatter: ``globe_mobile_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def globeMobileNumberPrefix(self) -> str:
        """Generate a globe mobile number prefix.

        Returns
        -------
        str
            Globe mobile number prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``globe_mobile_number_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def miscArea2LandlineNumber(self) -> str:
        """Generate a misc area2 landline number.

        Returns
        -------
        str
            Misc area2 landline number for the configured locale.

        Notes
        -----
        Faker formatter: ``misc_area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def miscLandlineIdentifier(self) -> str:
        """Generate a misc landline identifier.

        Returns
        -------
        str
            Misc landline identifier for the configured locale.

        Notes
        -----
        Faker formatter: ``misc_landline_identifier``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mobileNumber(self) -> str:
        """Generate a mobile number.

        Returns
        -------
        str
            Mobile number for the configured locale.

        Notes
        -----
        Faker formatter: ``mobile_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nonArea2LandlineAreaCode(self) -> str:
        """Generate a non area2 landline area code.

        Returns
        -------
        str
            Non area2 landline area code for the configured locale.

        Notes
        -----
        Faker formatter: ``non_area2_landline_area_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nonArea2LandlineNumber(self) -> str:
        """Generate a non area2 landline number.

        Returns
        -------
        str
            Non area2 landline number for the configured locale.

        Notes
        -----
        Faker formatter: ``non_area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pldtArea2LandlineNumber(self) -> str:
        """Generate a pldt area2 landline number.

        Returns
        -------
        str
            Pldt area2 landline number for the configured locale.

        Notes
        -----
        Faker formatter: ``pldt_area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def smartMobileNumber(self) -> str:
        """Generate a smart mobile number.

        Returns
        -------
        str
            Smart mobile number for the configured locale.

        Notes
        -----
        Faker formatter: ``smart_mobile_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def smartMobileNumberPrefix(self) -> str:
        """Generate a smart mobile number prefix.

        Returns
        -------
        str
            Smart mobile number prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``smart_mobile_number_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sunMobileNumber(self) -> str:
        """Generate a sun mobile number.

        Returns
        -------
        str
            Sun mobile number for the configured locale.

        Notes
        -----
        Faker formatter: ``sun_mobile_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sunMobileNumberPrefix(self) -> str:
        """Generate a sun mobile number prefix.

        Returns
        -------
        str
            Sun mobile number prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``sun_mobile_number_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def gsis(self) -> str:
        """Generate gsis.

        Returns
        -------
        str
            Gsis for the configured locale.

        Notes
        -----
        Faker formatter: ``gsis``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pagibig(self) -> str:
        """Generate a pagibig.

        Returns
        -------
        str
            Pagibig for the configured locale.

        Notes
        -----
        Faker formatter: ``pagibig``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def philhealth(self) -> str:
        """Generate a philhealth.

        Returns
        -------
        str
            Philhealth for the configured locale.

        Notes
        -----
        Faker formatter: ``philhealth``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sss(self) -> str:
        """Generate a sss.

        Returns
        -------
        str
            Sss for the configured locale.

        Notes
        -----
        Faker formatter: ``sss``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def umid(self) -> str:
        """Generate an umid.

        Returns
        -------
        str
            Umid for the configured locale.

        Notes
        -----
        Faker formatter: ``umid``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def municipality(self) -> str:
        """Generate a municipality.

        Returns
        -------
        str
            Municipality for the configured locale.

        Notes
        -----
        Faker formatter: ``municipality``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def municipalityCode(self) -> str:
        """Generate a municipality code.

        Returns
        -------
        str
            Municipality code for the configured locale.

        Notes
        -----
        Faker formatter: ``municipality_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provincesCode(self) -> str:
        """Generate a provinces code.

        Returns
        -------
        str
            Provinces code for the configured locale.

        Notes
        -----
        Faker formatter: ``provinces_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetMunicipality(self) -> str:
        """Generate a street municipality.

        Returns
        -------
        str
            Street municipality for the configured locale.

        Notes
        -----
        Faker formatter: ``street_municipality``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetProcer(self) -> str:
        """Generate a street procer.

        Returns
        -------
        str
            Street procer for the configured locale.

        Notes
        -----
        Faker formatter: ``street_procer``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetProvince(self) -> str:
        """Generate a street province.

        Returns
        -------
        str
            Street province for the configured locale.

        Notes
        -----
        Faker formatter: ``street_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateMercosur(self) -> str:
        """Generate a sample MERCOSUR license plate.

        Returns
        -------
        str
            MERCOSUR license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_mercosur``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateOld(self) -> str:
        """Generate a legacy license plate.

        Returns
        -------
        str
            Legacy license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_old``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyCuit(self) -> str:
        """Generate an Argentine company tax identifier.

        Returns
        -------
        str
            CUIT formatted for a company.

        Notes
        -----
        Faker formatter: ``company_cuit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cuil(self) -> str:
        """Generate an Argentine personal labor identifier.

        Returns
        -------
        str
            CUIL formatted for an individual.

        Notes
        -----
        Faker formatter: ``cuil``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cuit(self) -> str:
        """Generate an Argentine tax identifier.

        Returns
        -------
        str
            CUIT for an individual or company.

        Notes
        -----
        Faker formatter: ``cuit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dni(self) -> str:
        """Generate an Argentine national identity number.

        Returns
        -------
        str
            DNI digits for an individual.

        Notes
        -----
        Faker formatter: ``dni``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cif(self) -> str:
        """Generate a cif.

        Returns
        -------
        str
            A random Spanish CIF.

        Notes
        -----
        Faker formatter: ``cif``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nie(self) -> str:
        """Generate a nie.

        Returns
        -------
        str
            A random Spanish NIE.

        Notes
        -----
        Faker formatter: ``nie``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nif(self) -> str:
        """Generate a sample NIF.

        Returns
        -------
        str
            Tax identifier formatted for the selected locale.

        Notes
        -----
        Faker formatter: ``nif``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nuss(self, company: bool = ...) -> str:
        """Generate a nuss.

        Parameters
        ----------
        company : bool, optional
            Flag to indicate if we should generate a company NUSS.

        Returns
        -------
        str
            A random Spanish Social Security Number (Número de la Seguridad Social).

        Notes
        -----
        Faker formatter: ``nuss``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def commonStreetName(self) -> str:
        """Generate a common street name.

        Returns
        -------
        str
            Common street name for the configured locale.

        Notes
        -----
        Faker formatter: ``common_street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def commune(self) -> str:
        """Generate a commune.

        Returns
        -------
        str
            Commune for the configured locale.

        Notes
        -----
        Faker formatter: ``commune``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def communeAndRegion(self) -> str:
        """Generate a commune and region.

        Returns
        -------
        str
            Commune and region for the configured locale.

        Notes
        -----
        Faker formatter: ``commune_and_region``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def communeCode(self) -> str:
        """Generate a commune code.

        Returns
        -------
        str
            Commune code for the configured locale.

        Notes
        -----
        Faker formatter: ``commune_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def highwayName(self) -> str:
        """Generate a highway name.

        Returns
        -------
        str
            Highway name for the configured locale.

        Notes
        -----
        Faker formatter: ``highway_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def historicPeopleStreetName(self) -> str:
        """Generate a historic people street name.

        Returns
        -------
        str
            Historic people street name for the configured locale.

        Notes
        -----
        Faker formatter: ``historic_people_street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plantStreetName(self) -> str:
        """Generate a plant street name.

        Returns
        -------
        str
            Plant street name for the configured locale.

        Notes
        -----
        Faker formatter: ``plant_street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provinceCode(self) -> str:
        """Generate a province code.

        Returns
        -------
        str
            Province code for the configured locale.

        Notes
        -----
        Faker formatter: ``province_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def regionCode(self) -> str:
        """Generate a region code.

        Returns
        -------
        str
            Region code for the configured locale.

        Notes
        -----
        Faker formatter: ``region_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def roadName(self) -> str:
        """Generate a road name.

        Returns
        -------
        str
            Road name for the configured locale.

        Notes
        -----
        Faker formatter: ``road_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateDiplomatic(self) -> str:
        """Generate a diplomatic license plate.

        Returns
        -------
        str
            Diplomatic license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_diplomatic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateNew(self) -> str:
        """Generate a new-style license plate.

        Returns
        -------
        str
            New-style license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_new``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlatePolice(self) -> str:
        """Generate a police license plate.

        Returns
        -------
        str
            Police license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_police``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateTemporary(self) -> str:
        """Generate a temporary license plate.

        Returns
        -------
        str
            Temporary license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_temporary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyPrefix(self) -> str:
        """Generate a company prefix.

        Returns
        -------
        str
            Company prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``company_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def givenName(self) -> str:
        """Generate a given name.

        Returns
        -------
        str
            Given name for the configured locale.

        Notes
        -----
        Faker formatter: ``given_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def givenNameFemale(self) -> str:
        """Generate a female given name.

        Returns
        -------
        str
            Female given name for the configured locale.

        Notes
        -----
        Faker formatter: ``given_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def givenNameMale(self) -> str:
        """Generate a male given name.

        Returns
        -------
        str
            Male given name for the configured locale.

        Notes
        -----
        Faker formatter: ``given_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cellphoneBlock(self) -> str:
        """Generate a cellphone block.

        Returns
        -------
        str
            Cellphone block for the configured locale.

        Notes
        -----
        Faker formatter: ``cellphone_block``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def specialCode(self) -> str:
        """Generate a special code.

        Returns
        -------
        str
            Special code for the configured locale.

        Notes
        -----
        Faker formatter: ``special_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyRut(self) -> str:
        """Generate a company rut.

        Returns
        -------
        str
            A random Chilean RUT between 60.000.000 and 99.999.999.

        Notes
        -----
        Faker formatter: ``company_rut``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def personRut(self) -> str:
        """Generate a person rut.

        Returns
        -------
        str
            A random Chilean RUT between a 10 and 31.999.999 range.

        Notes
        -----
        Faker formatter: ``person_rut``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rut(self, min: int = ..., max: int = ...) -> str:
        """Generate a rut.

        Parameters
        ----------
        min : int, optional
            Minimum RUT to generate.
        max : int, optional
            Maximum RUT to generate.

        Returns
        -------
        str
            A random Chilean RUT between 35.000.000 and 99.999.999.

        Notes
        -----
        Faker formatter: ``rut``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def department(self) -> str:
        """Generate a department.

        Returns
        -------
        str
            Department for the configured locale.

        Notes
        -----
        Faker formatter: ``department``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def departmentCode(self) -> str:
        """Generate a department code.

        Returns
        -------
        str
            Department code for the configured locale.

        Notes
        -----
        Faker formatter: ``department_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def legalPersonNit(self) -> str:
        """Generate a legal person NIT.

        Returns
        -------
        str
            Legal person NIT for the configured locale.

        Notes
        -----
        Faker formatter: ``legal_person_nit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def legalPersonNitWithCheckDigit(self) -> str:
        """Generate a legal person NIT with check digit.

        Returns
        -------
        str
            Legal person NIT with check digit for the configured locale.

        Notes
        -----
        Faker formatter: ``legal_person_nit_with_check_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def naturalPersonNit(self) -> str:
        """Generate a natural person NIT.

        Returns
        -------
        str
            Natural person NIT for the configured locale.

        Notes
        -----
        Faker formatter: ``natural_person_nit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def naturalPersonNitWithCheckDigit(self) -> str:
        """Generate a natural person NIT with check digit.

        Returns
        -------
        str
            Natural person NIT with check digit for the configured locale.

        Notes
        -----
        Faker formatter: ``natural_person_nit_with_check_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nuip(self) -> str:
        """Generate a sample NUIP.

        Returns
        -------
        str
            NUIP for the configured locale.

        Notes
        -----
        Faker formatter: ``nuip``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def autonomousCommunity(self) -> str:
        """Generate an autonomous community.

        Returns
        -------
        str
            Autonomous community for the configured locale.

        Notes
        -----
        Faker formatter: ``autonomous_community``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def stateName(self) -> str:
        """Generate a state name.

        Returns
        -------
        str
            State name for the configured locale.

        Notes
        -----
        Faker formatter: ``state_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateByProvince(self, province_prefix: str | None = ...) -> str:
        """Generate a license plate by province.

        Parameters
        ----------
        province_prefix : str or None, optional
            Province prefix used on the license plate.

        Returns
        -------
        str
            Registration plate for the requested province.

        Notes
        -----
        Faker formatter: ``license_plate_by_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateUnified(self) -> str:
        """Generate a unified license plate.

        Returns
        -------
        str
            Unified license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_unified``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomNameComplements(self) -> str:
        """Generate random name complements.

        Returns
        -------
        str
            Random name complements for the configured locale.

        Notes
        -----
        Faker formatter: ``random_name_complements``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityAdjective(self) -> str:
        """Generate a city adjective.

        Returns
        -------
        str
            City adjective for the configured locale.

        Notes
        -----
        Faker formatter: ``city_adjective``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateByState(self, state_abbr: str | None = ...) -> str:
        """Generate a license plate by state.

        Parameters
        ----------
        state_abbr : str or None, optional
            State abbreviation used to select localized address data.

        Returns
        -------
        str
            Registration plate for the requested state.

        Notes
        -----
        Faker formatter: ``license_plate_by_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateCdmx(self) -> str:
        """Generate a license plate CDMX.

        Returns
        -------
        str
            License plate CDMX for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_cdmx``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateState(self) -> str:
        """Generate a license plate state.

        Returns
        -------
        str
            License plate state for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateStateAbbr(self) -> str:
        """Generate a license plate state abbreviation.

        Returns
        -------
        str
            License plate state abbreviation for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_state_abbr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def motorcycleLicensePlateCdmx(self) -> str:
        """Generate a motorcycle license plate CDMX.

        Returns
        -------
        str
            Motorcycle license plate CDMX for the configured locale.

        Notes
        -----
        Faker formatter: ``motorcycle_license_plate_cdmx``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def motorcycleLicensePlateNational(self) -> str:
        """Generate a motorcycle license plate national.

        Returns
        -------
        str
            Motorcycle license plate national for the configured locale.

        Notes
        -----
        Faker formatter: ``motorcycle_license_plate_national``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def publicTransportLicensePlate(self) -> str:
        """Generate a public transport license plate.

        Returns
        -------
        str
            Public transport license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``public_transport_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def publicTransportLicensePlateLettered(self) -> str:
        """Generate a lettered public transit license plate.

        Returns
        -------
        str
            Lettered public transit license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``public_transport_license_plate_lettered``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def publicTransportLicensePlateNumbered(self) -> str:
        """Generate a numbered public transit license plate.

        Returns
        -------
        str
            Numbered public transit license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``public_transport_license_plate_numbered``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def clabe(self, bank_code: int | None = ...) -> str:
        """Generate a sample CLABE.

        Parameters
        ----------
        bank_code : int or None, optional
            Bank identifier to include in the CLABE.

        Returns
        -------
        str
            A fake CLABE number.

        Notes
        -----
        Faker formatter: ``clabe``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def curp(self) -> str:
        """Generate a sample CURP.

        Returns
        -------
        str
            A random Mexican CURP (Unique Population Registry Code).

        Notes
        -----
        Faker formatter: ``curp``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def electorCode(self, gender: Literal["H", "M"] | None = ...) -> str:
        """Generate an elector code.

        Parameters
        ----------
        gender : Literal['H', 'M'] or None, optional
            Gender for which to generate the code. Will be randomly selected if not
            provided.

        Returns
        -------
        str
            A random INE elector code.

        Notes
        -----
        Faker formatter: ``elector_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rfc(self, natural: bool = ...) -> str:
        """Generate a sample RFC.

        Parameters
        ----------
        natural : bool, optional
            Whether to return the RFC of a natural person. Otherwise return the RFC
            of a legal person.

        Returns
        -------
        str
            A random Mexican RFC.

        Notes
        -----
        Faker formatter: ``rfc``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cedula(self, cedula_type: str | None = ...) -> str:
        """Generate a Venezuelan identity card number.

        Parameters
        ----------
        cedula_type : str or None, optional
            V or E, or None to let the provider choose.

        Returns
        -------
        str
            Identity card number with its type prefix.

        Notes
        -----
        Faker formatter: ``cedula``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rif(self, rif_type: str | None = ...) -> str:
        """Generate a Venezuelan tax registration number.

        Parameters
        ----------
        rif_type : str or None, optional
            V, E, J, P or G, or None to let the provider choose.

        Returns
        -------
        str
            RIF with its type prefix and check digit.

        Notes
        -----
        Faker formatter: ``rif``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameEst(self) -> str:
        """Generate an Estonian given name.

        Returns
        -------
        str
            Estonian given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_est``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleEst(self) -> str:
        """Generate an Estonian female given name.

        Returns
        -------
        str
            Estonian female given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_female_est``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleRus(self) -> str:
        """Generate a Russian female given name.

        Returns
        -------
        str
            Russian female given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_female_rus``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleEst(self) -> str:
        """Generate an Estonian male given name.

        Returns
        -------
        str
            Estonian male given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_male_est``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleRus(self) -> str:
        """Generate a Russian male given name.

        Returns
        -------
        str
            Russian male given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_male_rus``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameRus(self) -> str:
        """Generate a Russian given name.

        Returns
        -------
        str
            Russian given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_rus``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameEst(self) -> str:
        """Generate an Estonian family name.

        Returns
        -------
        str
            Estonian family name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_name_est``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameRus(self) -> str:
        """Generate a Russian family name.

        Returns
        -------
        str
            Russian family name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_name_rus``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyBusinessId(self) -> str:
        """Generate a company business ID.

        Returns
        -------
        str
            Company business ID for the configured locale.

        Notes
        -----
        Faker formatter: ``company_business_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyVat(self) -> str:
        """Generate a company VAT.

        Returns
        -------
        str
            Company VAT for the configured locale.

        Notes
        -----
        Faker formatter: ``company_vat``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishCatchPhrase(self) -> str:
        """Generate an English catch phrase.

        Returns
        -------
        str
            English catch phrase for the configured locale.

        Notes
        -----
        Faker formatter: ``english_catch_phrase``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomGoodServiceAdjective(self) -> str:
        """Generate a random good service adjective.

        Returns
        -------
        str
            Random good service adjective for the configured locale.

        Notes
        -----
        Faker formatter: ``random_good_service_adjective``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomGoodServiceAdjectiveChain(self) -> str:
        """Generate a random good service adjective chain.

        Returns
        -------
        str
            Random good service adjective chain for the configured locale.

        Notes
        -----
        Faker formatter: ``random_good_service_adjective_chain``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomNounIshGoodTrait(self) -> str:
        """Generate a noun describing a positive trait.

        Returns
        -------
        str
            Noun describing a positive trait for the configured locale.

        Notes
        -----
        Faker formatter: ``random_noun_ish_good_trait``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomObjectOfConcern(self) -> str:
        """Generate a subject of concern.

        Returns
        -------
        str
            Subject of concern for the configured locale.

        Notes
        -----
        Faker formatter: ``random_object_of_concern``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def apeCode(self, version: str | None = ...) -> str:
        """Generate an ape code.

        Parameters
        ----------
        version : str or None, optional
            Set to ``"naf-2003"`` to return a valid NAF 2003 APE code.

        Returns
        -------
        str
            Ape code for the configured locale.

        Notes
        -----
        Faker formatter: ``ape_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ide(self) -> str:
        """Generate an ide.

        Returns
        -------
        str
            Ide for the configured locale.

        Notes
        -----
        Faker formatter: ``ide``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def idi(self) -> str:
        """Generate an idi.

        Returns
        -------
        str
            Idi for the configured locale.

        Notes
        -----
        Faker formatter: ``idi``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rcsNumber(
        self,
        city: str = ...,
        letter: str = ...,
        siren: str = ...,
    ) -> str:
        """Generate a sample RCS number.

        Parameters
        ----------
        city : str, optional
            Force city name.
        letter : str, optional
            Force letter.
        siren : str, optional
            Force SIREN.

        Returns
        -------
        str
            RCS number for the configured locale.

        Notes
        -----
        Faker formatter: ``rcs_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def siren(self) -> str:
        """Generate a sample SIREN.

        Returns
        -------
        str
            SIREN for the configured locale.

        Notes
        -----
        Faker formatter: ``siren``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def siret(self, max_sequential_digits: int = ...) -> str:
        """Generate a sample SIRET.

        Parameters
        ----------
        max_sequential_digits : int, optional
            Maximum run of sequential digits allowed in the SIRET.

        Returns
        -------
        str
            SIRET for the configured locale.

        Notes
        -----
        Faker formatter: ``siret``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def uid(self) -> str:
        """Generate a sample UID.

        Returns
        -------
        str
            UID for the configured locale.

        Notes
        -----
        Faker formatter: ``uid``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def departmentName(self) -> str:
        """Generate a department name.

        Returns
        -------
        str
            Department name for the configured locale.

        Notes
        -----
        Faker formatter: ``department_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def departmentNumber(self) -> str:
        """Generate a department number.

        Returns
        -------
        str
            Department number for the configured locale.

        Notes
        -----
        Faker formatter: ``department_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def areaCodeWithSeparator(self) -> str:
        """Generate an area code with separator.

        Returns
        -------
        str
            Area code with separator for the configured locale.

        Notes
        -----
        Faker formatter: ``area_code_with_separator``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def areaCodeWithoutSeparator(self) -> str:
        """Generate an area code without separator.

        Returns
        -------
        str
            Area code without separator for the configured locale.

        Notes
        -----
        Faker formatter: ``area_code_without_separator``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dayOfWeekInGuj(self) -> str:
        """Generate a day of week in Gujarati.

        Returns
        -------
        str
            Day of week in Gujarati for the configured locale.

        Notes
        -----
        Faker formatter: ``day_of_week_in_guj``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def monthInGuj(self) -> str:
        """Generate a month in Gujarati.

        Returns
        -------
        str
            Month in Gujarati for the configured locale.

        Notes
        -----
        Faker formatter: ``month_in_guj``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def monthNameInGuj(self) -> str:
        """Generate a month name in Gujarati.

        Returns
        -------
        str
            Month name in Gujarati for the configured locale.

        Notes
        -----
        Faker formatter: ``month_name_in_guj``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetTitle(self) -> str:
        """Generate a street title.

        Returns
        -------
        str
            Street title for the configured locale.

        Notes
        -----
        Faker formatter: ``street_title``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityPart(self) -> str:
        """Generate a city part.

        Returns
        -------
        str
            City part for the configured locale.

        Notes
        -----
        Faker formatter: ``city_part``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def frequentStreetName(self) -> str:
        """Generate a frequent street name.

        Returns
        -------
        str
            Frequent street name for the configured locale.

        Notes
        -----
        Faker formatter: ``frequent_street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def realCityName(self) -> str:
        """Generate a city name.

        Returns
        -------
        str
            City name for the configured locale.

        Notes
        -----
        Faker formatter: ``real_city_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetAddressWithCounty(self) -> str:
        """Generate a street address with county.

        Returns
        -------
        str
            Street address with county for the configured locale.

        Notes
        -----
        Faker formatter: ``street_address_with_county``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleAbbreviated(self) -> str:
        """Generate an abbreviated female given name.

        Returns
        -------
        str
            Abbreviated female given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_female_abbreviated``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleAbbreviated(self) -> str:
        """Generate an abbreviated male given name.

        Returns
        -------
        str
            Abbreviated male given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_male_abbreviated``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def villagePrefix(self) -> str:
        """Generate a village prefix.

        Returns
        -------
        str
            Village prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``village_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def middleName(self) -> str:
        """Generate a middle name.

        Returns
        -------
        str
            Middle name for the configured locale.

        Notes
        -----
        Faker formatter: ``middle_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcodeCityProvince(self) -> str:
        """Generate a postal code city province.

        Returns
        -------
        str
            Postal code city province for the configured locale.

        Notes
        -----
        Faker formatter: ``postcode_city_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cie(self) -> str:
        """Generate a sample CIE.

        Returns
        -------
        str
            CIE for the configured locale.

        Notes
        -----
        Faker formatter: ``cie``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def isLeapYear(self, year: int) -> bool:
        """Return whether the supplied year is a leap year.

        Parameters
        ----------
        year : int
            Calendar year to check.

        Returns
        -------
        bool
            True if the supplied year contains a leap day.

        Notes
        -----
        Faker formatter: ``is_leap_year``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ban(self) -> str:
        """Generate a ban.

        Returns
        -------
        str
            Ban for the configured locale.

        Notes
        -----
        Faker formatter: ``ban``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def chome(self) -> str:
        """Generate a chome.

        Returns
        -------
        str
            Chome for the configured locale.

        Notes
        -----
        Faker formatter: ``chome``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def gou(self) -> str:
        """Generate a gou.

        Returns
        -------
        str
            Gou for the configured locale.

        Notes
        -----
        Faker formatter: ``gou``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def prefecture(self) -> str:
        """Generate a prefecture.

        Returns
        -------
        str
            Prefecture for the configured locale.

        Notes
        -----
        Faker formatter: ``prefecture``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def classificationNumber(self) -> str:
        """Generate a classification number.

        Returns
        -------
        str
            Classification number for the configured locale.

        Notes
        -----
        Faker formatter: ``classification_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kana(self) -> str:
        """Generate a kana.

        Returns
        -------
        str
            Kana for the configured locale.

        Notes
        -----
        Faker formatter: ``kana``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def serialNumber(self) -> str:
        """Generate a serial number.

        Returns
        -------
        str
            Serial number for the configured locale.

        Notes
        -----
        Faker formatter: ``serial_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jan(self, length: int = ...) -> str:
        """Generate a JAN barcode.

        Parameters
        ----------
        length : int, optional
            Number of digits in the JAN barcode.

        Returns
        -------
        str
            A JAN barcode including its check digit.

        Notes
        -----
        Faker formatter: ``jan``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jan13(self) -> str:
        """Generate a JAN-13 barcode.

        Returns
        -------
        str
            A 13-digit JAN barcode including its check digit.

        Notes
        -----
        Faker formatter: ``jan13``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jan8(self) -> str:
        """Generate a JAN-8 barcode.

        Returns
        -------
        str
            A 8-digit JAN barcode including its check digit.

        Notes
        -----
        Faker formatter: ``jan8``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyCategory(self) -> str:
        """Generate a company category.

        Returns
        -------
        str
            Company category for the configured locale.

        Notes
        -----
        Faker formatter: ``company_category``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def traditionalMonthName(self) -> str:
        """Generate a traditional month name.

        Returns
        -------
        str
            Traditional month name for the configured locale.

        Notes
        -----
        Faker formatter: ``traditional_month_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstKanaName(self) -> str:
        """Generate a first kana name.

        Returns
        -------
        str
            First kana name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_kana_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstKanaNameFemale(self) -> str:
        """Generate a female first kana name.

        Returns
        -------
        str
            Female first kana name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_kana_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstKanaNameMale(self) -> str:
        """Generate a male first kana name.

        Returns
        -------
        str
            Male first kana name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_kana_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemalePair(self) -> tuple[str, str, str]:
        """Generate set of equivalent female given names.

        Returns
        -------
        tuple[str, str, str]
            Set of equivalent female given names for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_female_pair``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMalePair(self) -> tuple[str, str, str]:
        """Generate set of equivalent male given names.

        Returns
        -------
        tuple[str, str, str]
            Set of equivalent male given names for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_male_pair``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNamePair(self) -> tuple[str, str, str]:
        """Generate a given name in three writing systems.

        Returns
        -------
        tuple[str, str, str]
            Given name with matching kana and romanized spellings.

        Notes
        -----
        Faker formatter: ``first_name_pair``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstRomanizedName(self) -> str:
        """Generate a first romanized name.

        Returns
        -------
        str
            First romanized name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_romanized_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstRomanizedNameFemale(self) -> str:
        """Generate a female first romanized name.

        Returns
        -------
        str
            Female first romanized name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_romanized_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstRomanizedNameMale(self) -> str:
        """Generate a male first romanized name.

        Returns
        -------
        str
            Male first romanized name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_romanized_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kanaName(self) -> str:
        """Generate a kana name.

        Returns
        -------
        str
            Kana name for the configured locale.

        Notes
        -----
        Faker formatter: ``kana_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kanaNameFemale(self) -> str:
        """Generate a female kana name.

        Returns
        -------
        str
            Female kana name for the configured locale.

        Notes
        -----
        Faker formatter: ``kana_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kanaNameMale(self) -> str:
        """Generate a male kana name.

        Returns
        -------
        str
            Male kana name for the configured locale.

        Notes
        -----
        Faker formatter: ``kana_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastKanaName(self) -> str:
        """Generate a last kana name.

        Returns
        -------
        str
            Last kana name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_kana_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNamePair(self) -> tuple[str, str, str]:
        """Generate a family name in three writing systems.

        Returns
        -------
        tuple[str, str, str]
            Family name with matching kana and romanized spellings.

        Notes
        -----
        Faker formatter: ``last_name_pair``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastRomanizedName(self) -> str:
        """Generate a last romanized name.

        Returns
        -------
        str
            Last romanized name for the configured locale.

        Notes
        -----
        Faker formatter: ``last_romanized_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def romanizedName(self) -> str:
        """Generate a romanized name.

        Returns
        -------
        str
            Romanized name for the configured locale.

        Notes
        -----
        Faker formatter: ``romanized_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def romanizedNameFemale(self) -> str:
        """Generate a female romanized name.

        Returns
        -------
        str
            Female romanized name for the configured locale.

        Notes
        -----
        Faker formatter: ``romanized_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def romanizedNameMale(self) -> str:
        """Generate a male romanized name.

        Returns
        -------
        str
            Male romanized name for the configured locale.

        Notes
        -----
        Faker formatter: ``romanized_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def addressDetail(self) -> str:
        """Generate an address detail.

        Returns
        -------
        str
            Address detail for the configured locale.

        Notes
        -----
        Faker formatter: ``address_detail``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def borough(self) -> str:
        """Generate a borough.

        Returns
        -------
        str
            Borough for the configured locale.

        Notes
        -----
        Faker formatter: ``borough``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingDong(self) -> str:
        """Generate a building dong.

        Returns
        -------
        str
            Building dong for the configured locale.

        Notes
        -----
        Faker formatter: ``building_dong``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingNumberSegregated(self) -> str:
        """Generate a separate building number.

        Returns
        -------
        str
            A random building number distinguished with sub-building-number(가지 번호).

        Notes
        -----
        Faker formatter: ``building_number_segregated``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingNumberUnderground(self) -> str:
        """Generate an underground building number.

        Returns
        -------
        str
            A random building number with undergrond entrances.

        Notes
        -----
        Faker formatter: ``building_number_underground``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingSuffix(self) -> str:
        """Generate a building suffix.

        Returns
        -------
        str
            Building suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``building_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def landAddress(self) -> str:
        """Generate a land address.

        Returns
        -------
        str
            Land address for the configured locale.

        Notes
        -----
        Faker formatter: ``land_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def landNumber(self) -> str:
        """Generate a land number.

        Returns
        -------
        str
            Land number for the configured locale.

        Notes
        -----
        Faker formatter: ``land_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def metropolitanCity(self) -> str:
        """Generate a metropolitan city.

        Returns
        -------
        str
            Metropolitan city for the configured locale.

        Notes
        -----
        Faker formatter: ``metropolitan_city``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def oldPostalCode(self) -> str:
        """Generate an old postal code.

        Returns
        -------
        str
            Old postal code for the configured locale.

        Notes
        -----
        Faker formatter: ``old_postal_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalCode(self) -> str:  # NOSONAR(S1845) - Distinct Faker formatter names.
        """Generate a postal code.

        Returns
        -------
        str
            Postal code for the configured locale.

        Notes
        -----
        Faker formatter: ``postal_code``.
        Keep this formatter distinct from Faker's ``postalcode`` formatter.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def road(self) -> str:
        """Generate a road.

        Returns
        -------
        str
            Road for the configured locale.

        Notes
        -----
        Faker formatter: ``road``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def roadAddress(self) -> str:
        """Generate a road address.

        Returns
        -------
        str
            Road address for the configured locale.

        Notes
        -----
        Faker formatter: ``road_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def roadNumber(self) -> str:
        """Generate a road number.

        Returns
        -------
        str
            Road number for the configured locale.

        Notes
        -----
        Faker formatter: ``road_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def roadSuffix(self) -> str:
        """Generate a road suffix.

        Returns
        -------
        str
            Road suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``road_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def townSuffix(self) -> str:
        """Generate a town suffix.

        Returns
        -------
        str
            Town suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``town_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def brandSuffix(self) -> str:
        """Generate a brand suffix.

        Returns
        -------
        str
            Brand suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``brand_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyNameWord(self) -> str:
        """Generate a company name word.

        Returns
        -------
        str
            Company name word for the configured locale.

        Notes
        -----
        Faker formatter: ``company_name_word``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateCar(self) -> str:
        """Generate a car license plate.

        Returns
        -------
        str
            Car license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_car``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateMotorbike(self) -> str:
        """Generate a motorcycle license plate.

        Returns
        -------
        str
            Motorcycle license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``license_plate_motorbike``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameUnisex(self) -> str:
        """Generate a unisex given name.

        Returns
        -------
        str
            Unisex given name for the configured locale.

        Notes
        -----
        Faker formatter: ``first_name_unisex``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetNameAdjectiveFeminine(self) -> str:
        """Generate a feminine street name adjective.

        Returns
        -------
        str
            Feminine street name adjective for the configured locale.

        Notes
        -----
        Faker formatter: ``street_name_adjective_feminine``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetNameUniversal(self) -> str:
        """Generate a gender-neutral street name.

        Returns
        -------
        str
            Gender-neutral street name for the configured locale.

        Notes
        -----
        Faker formatter: ``street_name_universal``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixFeminine(self) -> str:
        """Generate a feminine street prefix.

        Returns
        -------
        str
            Feminine street prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_prefix_feminine``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixFeminineShort(self) -> str:
        """Generate a short feminine street prefix.

        Returns
        -------
        str
            Short feminine street prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_prefix_feminine_short``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixMasculine(self) -> str:
        """Generate a masculine street prefix.

        Returns
        -------
        str
            Masculine street prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_prefix_masculine``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixMasculineShort(self) -> str:
        """Generate a short masculine street prefix.

        Returns
        -------
        str
            Short masculine street prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_prefix_masculine_short``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateRegexFormats(self) -> list[str]:
        """List the patterns used for license plates.

        Returns
        -------
        list[str]
            Regular expressions describing the supported license plate formats.

        Notes
        -----
        Faker formatter: ``license_plate_regex_formats``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localRegon(self) -> str:
        """Generate a local REGON.

        Returns
        -------
        str
            Local REGON for the configured locale.

        Notes
        -----
        Faker formatter: ``local_regon``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def regon(self) -> str:
        """Generate a sample REGON.

        Returns
        -------
        str
            REGON for the configured locale.

        Notes
        -----
        Faker formatter: ``regon``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def identityCardNumber(self) -> str:
        """Generate an identity card number.

        Returns
        -------
        str
            Identity card number for the configured locale.

        Notes
        -----
        Faker formatter: ``identity_card_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nip(self) -> str:
        """Generate a sample NIP.

        Returns
        -------
        str
            NIP for the configured locale.

        Notes
        -----
        Faker formatter: ``nip``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pesel(
        self,
        date_of_birth: datetime.datetime | None = ...,
        sex: str | None = ...,
    ) -> str:
        """Generate a sample PESEL.

        Parameters
        ----------
        date_of_birth : datetime or None, optional
            Date of birth to encode in the PESEL.
        sex : str or None, optional
            Sex category used when generating the record.

        Returns
        -------
        str
            PESEL for the configured locale.

        Notes
        -----
        Faker formatter: ``pesel``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def peselComputeCheckDigit(self, pesel: str) -> int:
        """Calculate the check digit of a PESEL identifier.

        Parameters
        ----------
        pesel : str
            PESEL digits to use in the checksum calculation.

        Returns
        -------
        int
            Check digit calculated from the PESEL digits.

        Notes
        -----
        Faker formatter: ``pesel_compute_check_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pwzDoctor(self) -> str:
        """Generate a sample PWZ medical registration number.

        Returns
        -------
        str
            PWZ medical registration number for the configured locale.

        Notes
        -----
        Faker formatter: ``pwz_doctor``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pwzDoctorComputeCheckDigit(self, x: Sequence[int]) -> int:
        """Calculate the check digit of a doctor identifier.

        Parameters
        ----------
        x : Sequence[int]
            Registration digits used to calculate the check digit.

        Returns
        -------
        int
            Check digit calculated from the medical registration digits.

        Notes
        -----
        Faker formatter: ``pwz_doctor_compute_check_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pwzNurse(self, kind: str = ...) -> str:
        """Generate a sample PWZ nursing registration number.

        Parameters
        ----------
        kind : str, optional
            Nursing registration category.

        Returns
        -------
        str
            PWZ nursing registration number for the configured locale.

        Notes
        -----
        Faker formatter: ``pwz_nurse``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bairro(self) -> str:
        """Generate a bairro.

        Returns
        -------
        str
            Bairro for the configured locale.

        Notes
        -----
        Faker formatter: ``bairro``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def estado(self) -> tuple[str, str]:
        """Generate a Brazilian state and abbreviation.

        Returns
        -------
        tuple[str, str]
            Brazilian state name and abbreviation.

        Notes
        -----
        Faker formatter: ``estado``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def estadoNome(self) -> str:
        """Generate a Brazilian state name.

        Returns
        -------
        str
            Brazilian state name.

        Notes
        -----
        Faker formatter: ``estado_nome``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def estadoSigla(self) -> str:
        """Generate a Brazilian state abbreviation.

        Returns
        -------
        str
            Abbreviation of a Brazilian state.

        Notes
        -----
        Faker formatter: ``estado_sigla``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def neighborhood(self) -> str:
        """Generate a neighborhood.

        Returns
        -------
        str
            Neighborhood for the configured locale.

        Notes
        -----
        Faker formatter: ``neighborhood``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cnpj(self, use_alphanumeric: bool = ...) -> str:
        """Generate a sample CNPJ.

        Parameters
        ----------
        use_alphanumeric : bool, optional
            Permit letters alongside digits in the company identifier.

        Returns
        -------
        str
            CNPJ for the configured locale.

        Notes
        -----
        Faker formatter: ``cnpj``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyId(self, use_alphanumeric: bool = ...) -> str:
        """Generate a company ID.

        Parameters
        ----------
        use_alphanumeric : bool, optional
            Permit letters alongside digits in the company identifier.

        Returns
        -------
        str
            Company ID for the configured locale.

        Notes
        -----
        Faker formatter: ``company_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cin(self) -> str:
        """Generate a cin.

        Returns
        -------
        str
            Cin for the configured locale.

        Notes
        -----
        Faker formatter: ``cin``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cpf(self) -> str:
        """Generate a sample CPF.

        Returns
        -------
        str
            CPF for the configured locale.

        Notes
        -----
        Faker formatter: ``cpf``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rg(self) -> str:
        """Generate a sample RG.

        Returns
        -------
        str
            RG for the configured locale.

        Notes
        -----
        Faker formatter: ``rg``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def concelho(self) -> str:
        """Generate a concelho.

        Returns
        -------
        str
            Concelho for the configured locale.

        Notes
        -----
        Faker formatter: ``concelho``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def distrito(self) -> str:
        """Generate a distrito.

        Returns
        -------
        str
            Distrito for the configured locale.

        Notes
        -----
        Faker formatter: ``distrito``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def freguesia(self) -> str:
        """Generate a freguesia.

        Returns
        -------
        str
            Freguesia for the configured locale.

        Notes
        -----
        Faker formatter: ``freguesia``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def placeName(self) -> str:
        """Generate a place name.

        Returns
        -------
        str
            Place name for the configured locale.

        Notes
        -----
        Faker formatter: ``place_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nationality(self) -> str:
        """Generate a nationality.

        Returns
        -------
        str
            Nationality for the configured locale.

        Notes
        -----
        Faker formatter: ``nationality``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateLetter(self) -> str:
        """Generate a plate letter.

        Returns
        -------
        str
            Plate letter for the configured locale.

        Notes
        -----
        Faker formatter: ``plate_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateNumber(self) -> str:
        """Generate a plate number.

        Returns
        -------
        str
            Plate number for the configured locale.

        Notes
        -----
        Faker formatter: ``plate_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateNumberExtra(self) -> str:
        """Generate an extra license plate number.

        Returns
        -------
        str
            Extra license plate number for the configured locale.

        Notes
        -----
        Faker formatter: ``plate_number_extra``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateNumberSpecial(self) -> str:
        """Generate a special license plate number.

        Returns
        -------
        str
            Special license plate number for the configured locale.

        Notes
        -----
        Faker formatter: ``plate_number_special``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateSuffix(self) -> str:
        """Generate a plate suffix.

        Returns
        -------
        str
            Plate suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``plate_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vehicleCategory(self) -> str:
        """Generate a vehicle category.

        Returns
        -------
        str
            Vehicle category for the configured locale.

        Notes
        -----
        Faker formatter: ``vehicle_category``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bic(self) -> str:
        """Generate a sample BIC.

        Returns
        -------
        str
            BIC for the configured locale.

        Notes
        -----
        Faker formatter: ``bic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def checkingAccount(self) -> str:
        """Generate a checking account.

        Returns
        -------
        str
            Checking account for the configured locale.

        Notes
        -----
        Faker formatter: ``checking_account``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def correspondentAccount(self) -> str:
        """Generate a correspondent account.

        Returns
        -------
        str
            Correspondent account for the configured locale.

        Notes
        -----
        Faker formatter: ``correspondent_account``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def businessesInn(self) -> str:
        """Generate a corporate INN.

        Returns
        -------
        str
            Corporate INN for the configured locale.

        Notes
        -----
        Faker formatter: ``businesses_inn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def businessesOgrn(self) -> str:
        """Generate a corporate OGRN.

        Returns
        -------
        str
            Corporate OGRN for the configured locale.

        Notes
        -----
        Faker formatter: ``businesses_ogrn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def individualsInn(self) -> str:
        """Generate a personal INN.

        Returns
        -------
        str
            Personal INN for the configured locale.

        Notes
        -----
        Faker formatter: ``individuals_inn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def individualsOgrn(self) -> str:
        """Generate a personal OGRN.

        Returns
        -------
        str
            Personal OGRN for the configured locale.

        Notes
        -----
        Faker formatter: ``individuals_ogrn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kpp(self) -> str:
        """Generate a sample KPP.

        Returns
        -------
        str
            KPP for the configured locale.

        Notes
        -----
        Faker formatter: ``kpp``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def snils(self) -> str:
        """Generate a sample SNILS.

        Returns
        -------
        str
            SNILS for the configured locale.

        Notes
        -----
        Faker formatter: ``snils``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def middleNameFemale(self) -> str:
        """Generate a female middle name.

        Returns
        -------
        str
            Female middle name for the configured locale.

        Notes
        -----
        Faker formatter: ``middle_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def middleNameMale(self) -> str:
        """Generate a male middle name.

        Returns
        -------
        str
            Male middle name for the configured locale.

        Notes
        -----
        Faker formatter: ``middle_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def orgAndVatId(self, long: bool = ..., dash: bool = ...) -> tuple[str, str]:
        """Generate an organization identifier and its VAT identifier.

        Parameters
        ----------
        long : bool, optional
            Use the extended representation of the identifier.
        dash : bool, optional
            Include the separator in the formatted identifier.

        Returns
        -------
        tuple[str, str]
            Organization identifier and its corresponding VAT identifier.

        Notes
        -----
        Faker formatter: ``org_and_vat_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def orgId(self, long: bool = ..., dash: bool = ...) -> str:
        """Generate an organization identifier.

        Parameters
        ----------
        long : bool, optional
            Use the extended representation of the identifier.
        dash : bool, optional
            Include the separator in the formatted identifier.

        Returns
        -------
        str
            Organization identifier in the requested representation.

        Notes
        -----
        Faker formatter: ``org_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def amphoe(self) -> str:
        """Generate an amphoe.

        Returns
        -------
        str
            Amphoe for the configured locale.

        Notes
        -----
        Faker formatter: ``amphoe``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tambon(self) -> str:
        """Generate a tambon.

        Returns
        -------
        str
            Tambon for the configured locale.

        Notes
        -----
        Faker formatter: ``tambon``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyLimitedPrefix(self) -> str:
        """Generate a company limited prefix.

        Returns
        -------
        str
            Company limited prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``company_limited_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyLimitedSuffix(self) -> str:
        """Generate a company limited suffix.

        Returns
        -------
        str
            Company limited suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``company_limited_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nonprofitPrefix(self) -> str:
        """Generate a nonprofit prefix.

        Returns
        -------
        str
            Nonprofit prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``nonprofit_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def diplomaticLicensePlate(self) -> str:
        """Generate a diplomatic license plate.

        Returns
        -------
        str
            Diplomatic license plate for the configured locale.

        Notes
        -----
        Faker formatter: ``diplomatic_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateLetterPrefix(self, region_name: str | None = ...) -> str:
        """Generate a regional plate letter prefix.

        Parameters
        ----------
        region_name : str or None, optional
            Region whose vehicle plate code should be used.

        Returns
        -------
        str
            Regional plate letter prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``plate_letter_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateLetterSuffix(self) -> str:
        """Generate a plate letter suffix.

        Returns
        -------
        str
            Plate letter suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``plate_letter_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateRegionCode(self, region_name: str | None = ...) -> str:
        """Generate a vehicle registration region code.

        Parameters
        ----------
        region_name : str or None, optional
            Region whose vehicle plate code should be used.

        Returns
        -------
        str
            Vehicle registration region code for the configured locale.

        Notes
        -----
        Faker formatter: ``plate_region_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def fullName(
        self,
        gender: Literal["M", "F", "X"] | None = ...,
        short: bool | None = ...,
    ) -> str:
        """Generate a full name.

        Parameters
        ----------
        gender : Literal['M', 'F', 'X'] or None, optional
            Gender category used to select the name.
        short : bool or None, optional
            Use the short form of the name.

        Returns
        -------
        str
            Full name for the configured locale.

        Notes
        -----
        Faker formatter: ``full_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def communeName(self) -> str:
        """Generate a localized commune name.

        Returns
        -------
        str
            Name of a commune in the selected locale.

        Notes
        -----
        Faker formatter: ``commune_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def communePrefix(self) -> Any:
        """Generate a localized commune prefix.

        Returns
        -------
        Any
            Prefix used before a local commune name.

        Notes
        -----
        Faker formatter: ``commune_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def numberedStreet(self) -> str:
        """Generate a localized street number with at most three digits.

        Returns
        -------
        str
            Street number with at most three digits.

        Notes
        -----
        Faker formatter: ``numbered_street``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provinceName(self) -> str:
        """Generate a localized province name.

        Returns
        -------
        str
            Name of a province in the selected locale.

        Notes
        -----
        Faker formatter: ``province_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provincePrefix(self) -> str:
        """Generate a localized province prefix.

        Returns
        -------
        str
            Prefix used before a local province name.

        Notes
        -----
        Faker formatter: ``province_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subStreet(self) -> str:
        """Generate a localized sub-street address component.

        Returns
        -------
        str
            Secondary street component of the generated address.

        Notes
        -----
        Faker formatter: ``sub_street``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subStreetPrefix(self) -> str:
        """Generate a localized sub-street prefix.

        Returns
        -------
        str
            Prefix of the secondary street component.

        Notes
        -----
        Faker formatter: ``sub_street_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def viBuildingNumberFormat(self) -> str:
        """Select a Vietnamese building-number format.

        Returns
        -------
        str
            Template used to construct a Vietnamese building number.

        Notes
        -----
        Faker formatter: ``vi_building_number_format``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def phonenumberPrefix(self) -> int:
        """Generate a phone number prefix.

        Returns
        -------
        int
            Phone number prefix for the configured locale.

        Notes
        -----
        Faker formatter: ``phonenumber_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityNameSuffix(self) -> str:
        """Generate a city name suffix.

        Returns
        -------
        str
            City name suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``city_name_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sectionNumber(self) -> str:
        """Generate a section number.

        Returns
        -------
        str
            Section number for the configured locale.

        Notes
        -----
        Faker formatter: ``section_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetNameSuffix(self) -> str:
        """Generate a street name suffix.

        Returns
        -------
        str
            Street name suffix for the configured locale.

        Notes
        -----
        Faker formatter: ``street_name_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def minguoYear(self) -> str:
        """Generate a minguo year.

        Returns
        -------
        str
            Minguo year for the configured locale.

        Notes
        -----
        Faker formatter: ``minguo_year``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

class _OptionalProviderMethods:
    """Generate provider values with a configurable probability."""

    def address(self, *, prob: float = ...) -> str | None:
        """Generate a localized postal address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal address formatted for the selected locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def administrativeUnit(self, *, prob: float = ...) -> str | None:
        """Generate a localized administrative unit name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Local administrative division name. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``administrative_unit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bothify(
        self,
        text: str = ...,
        letters: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Replace numeric and alphabetic placeholders with random characters.

        Number signs produce digits, percent signs produce nonzero digits and
        dollar signs produce digits from two to nine. Exclamation marks and at
        signs permit empty replacements.
        Question marks draw characters from the supplied letters.

        Parameters
        ----------
        text : str, optional
            Pattern containing placeholders to replace.
        letters : str, optional
            Character population used for alphabetic placeholders.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Text with numeric and alphabetic placeholders expanded. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``bothify``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingNumber(self, *, prob: float = ...) -> str | None:
        """Generate a building number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street number in the local address format. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``building_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def city(self, *, prob: float = ...) -> str | None:
        """Generate a city.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City name drawn from the active locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``city``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityPrefix(self, *, prob: float = ...) -> str | None:
        """Generate a city prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City prefix for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``city_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def citySuffix(self, *, prob: float = ...) -> str | None:
        """Generate a city suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City suffix for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``city_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def country(self, *, prob: float = ...) -> str | None:
        """Generate a country.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Country name in the selected language. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``country``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def countryCode(
        self,
        representation: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a country code.

        Parameters
        ----------
        representation : str, optional
            Country-code representation, such as alpha-2 or alpha-3.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Country identifier in the requested representation. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``country_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currentCountry(self, *, prob: float = ...) -> str | None:
        """Return the country associated with the selected locale.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Country name associated with the selected locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``current_country``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currentCountryCode(self, *, prob: float = ...) -> str | None:
        """Return the country code associated with the selected locale.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Country code associated with the selected locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``current_country_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def hexify(
        self,
        text: str = ...,
        upper: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Replace hexadecimal placeholders with random digits.

        Parameters
        ----------
        text : str, optional
            Pattern containing placeholders to replace.
        upper : bool, optional
            Use uppercase letters for hexadecimal digits.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Text with each hexadecimal placeholder expanded. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``hexify``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def languageCode(self, *, prob: float = ...) -> str | None:
        """Generate a language code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Language identifier selected from the available codes. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``language_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lexify(
        self,
        text: str = ...,
        letters: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Fill question marks with characters from a letter set.

        Parameters
        ----------
        text : str, optional
            Pattern containing placeholders to replace.
        letters : str, optional
            Character population used for alphabetic placeholders.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Text with question marks replaced by selected letters. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``lexify``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def locale(self, *, prob: float = ...) -> str | None:
        """Select a locale identifier.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Locale identifier consisting of language and territory codes. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``locale``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def militaryApo(self, *, prob: float = ...) -> str | None:
        """Generate a military APO address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Military APO address for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``military_apo``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def militaryDpo(self, *, prob: float = ...) -> str | None:
        """Generate a military DPO address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Military DPO address for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``military_dpo``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def militaryShip(self, *, prob: float = ...) -> str | None:
        """Generate a military ship.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Military ship for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``military_ship``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def militaryState(self, *, prob: float = ...) -> str | None:
        """Generate a military state.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Military state for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``military_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def numerify(self, text: str = ..., *, prob: float = ...) -> str | None:
        """Replace numeric placeholders with random digits.

        Number signs produce digits, percent signs produce nonzero digits and
        dollar signs produce digits from two to nine. Exclamation marks and at
        signs permit empty replacements.

        Parameters
        ----------
        text : str, optional
            Pattern containing placeholders to replace.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Text with the numeric placeholders expanded. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``numerify``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalcode(self, *, prob: float = ...) -> str | None:
        """Generate a postal code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code matching the local address format. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postalcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalcodeInState(
        self,
        state_abbr: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Select a postal code within the requested state.

        Parameters
        ----------
        state_abbr : str or None, optional
            State abbreviation used to select localized address data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code assigned to the requested state. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postalcode_in_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalcodePlus4(self, *, prob: float = ...) -> str | None:
        """Generate a postal code with a four-digit extension.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code with a four-digit delivery extension. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postalcode_plus4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcode(self, *, prob: float = ...) -> str | None:
        """Generate a postal code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code matching the local address format. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcodeInState(
        self,
        state_abbr: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Select a postal code within the requested state.

        Parameters
        ----------
        state_abbr : str or None, optional
            A state abbreviation.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code assigned to the requested state. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postcode_in_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomChoices(
        self,
        elements: Collection[T] | OrderedDict[T, float],
        length: int | None = ...,
        *,
        prob: float = ...,
    ) -> Sequence[T] | None:
        """Select random elements with replacement from a population.

        Parameters
        ----------
        elements : Collection[T] or OrderedDict[T, float]
            Population to sample with optional OrderedDict weights.
        length : int or None, optional
            Number of elements to draw from the population.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Sequence[T] or None
            Sampled elements in draw order, including possible repeats. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_choices``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomChoices(
        self,
        *,
        length: int | None = ...,
        prob: float = ...,
    ) -> Sequence[str] | None:
        """Select random elements with replacement from a population.

        Parameters
        ----------
        length : int or None, optional
            Number of elements to draw from the population.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Sequence[str] or None
            Sampled elements in draw order, including possible repeats. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Use Faker's default string population when elements is omitted.
        Faker formatter: ``random_choices``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomDigit(self, *, prob: float = ...) -> int | None:
        """Generate a digit.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            One digit from zero through nine. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomDigitAboveTwo(self, *, prob: float = ...) -> int | None:
        """Select a digit between two and nine.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            One digit from two through nine. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_digit_above_two``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomDigitNotNull(self, *, prob: float = ...) -> int | None:
        """Select a nonzero digit.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            One digit from one through nine. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_digit_not_null``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomDigitNotNullOrEmpty(self, *, prob: float = ...) -> int | str | None:
        """Select a nonzero digit or an empty string.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or str or None
            A nonzero digit or the empty string. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_digit_not_null_or_empty``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomDigitOrEmpty(self, *, prob: float = ...) -> int | str | None:
        """Select a digit or an empty string.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or str or None
            A digit from zero through nine or the empty string. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_digit_or_empty``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomElement(
        self,
        elements: Collection[T] | OrderedDict[T, float],
        *,
        prob: float = ...,
    ) -> T | None:
        """Select one random element from a population.

        Parameters
        ----------
        elements : Collection[T] or OrderedDict[T, float]
            Population to sample with optional OrderedDict weights.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        T or None
            One element drawn from the selected population. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_element``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomElement(self, *, prob: float = ...) -> str | None:
        """Select one random element from a population.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            One element drawn from the selected population. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Use Faker's default string population when elements is omitted.
        Faker formatter: ``random_element``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomElements(
        self,
        elements: Collection[T] | OrderedDict[T, float],
        length: int | None = ...,
        unique: bool = ...,
        use_weighting: bool | None = ...,
        *,
        prob: float = ...,
    ) -> Sequence[T] | None:
        """Select random elements with optional uniqueness and weights.

        Parameters
        ----------
        elements : Collection[T] or OrderedDict[T, float]
            Population to sample with optional OrderedDict weights.
        length : int or None, optional
            Number of elements to draw from the population.
        unique : bool, optional
            Require distinct elements within the generated sample.
        use_weighting : bool or None, optional
            Apply element weights when supported by the provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Sequence[T] or None
            Elements drawn according to the requested size and uniqueness policy.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_elements``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomElements(
        self,
        *,
        length: int | None = ...,
        unique: bool = ...,
        use_weighting: bool | None = ...,
        prob: float = ...,
    ) -> Sequence[str] | None:
        """Select random elements with optional uniqueness and weights.

        Parameters
        ----------
        length : int or None, optional
            Number of elements to draw from the population.
        unique : bool, optional
            Require distinct elements within the generated sample.
        use_weighting : bool or None, optional
            Apply element weights when supported by the provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Sequence[str] or None
            Elements drawn according to the requested size and uniqueness policy.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Use Faker's default string population when elements is omitted.
        Faker formatter: ``random_elements``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomInt(
        self,
        min: int = ...,
        max: int = ...,
        step: int = ...,
        *,
        prob: float = ...,
    ) -> int | None:
        """Generate an integer between inclusive bounds using a step.

        Parameters
        ----------
        min : int, optional
            Inclusive lower bound for the generated value.
        max : int, optional
            Inclusive upper bound for the generated value.
        step : int, optional
            Distance between eligible integers within the requested interval.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            A value sampled from ``range(min, max + 1, step)``. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_int``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomLetter(self, *, prob: float = ...) -> str | None:
        """Choose an ASCII letter.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            One uppercase or lowercase ASCII letter. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomLetters(
        self,
        length: int = ...,
        *,
        prob: float = ...,
    ) -> Sequence[str] | None:
        """Generate random letters.

        Parameters
        ----------
        length : int, optional
            Number of letters to select.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Sequence[str] or None
            Sequence of randomly selected letters. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_letters``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomLowercaseLetter(self, *, prob: float = ...) -> str | None:
        """Generate a random lowercase letter.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            One lowercase ASCII letter. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_lowercase_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomNumber(
        self,
        digits: int | None = ...,
        fix_len: bool = ...,
        *,
        prob: float = ...,
    ) -> int | None:
        """Generate an integer with the requested number of digits.

        Parameters
        ----------
        digits : int or None, optional
            Number of digits in the generated integer.
        fix_len : bool, optional
            Require the generated integer to contain exactly digits digits.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Integer constrained by the requested number of digits. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomSample(
        self,
        elements: Collection[T] | OrderedDict[T, float],
        length: int | None = ...,
        *,
        prob: float = ...,
    ) -> Sequence[T] | None:
        """Select random elements without replacement from a population.

        Parameters
        ----------
        elements : Collection[T] or OrderedDict[T, float]
            Population to sample with optional OrderedDict weights.
        length : int or None, optional
            Number of elements to draw from the population.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Sequence[T] or None
            Sampled elements without replacement. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_sample``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def randomSample(
        self,
        *,
        length: int | None = ...,
        prob: float = ...,
    ) -> Sequence[str] | None:
        """Select random elements without replacement from a population.

        Parameters
        ----------
        length : int or None, optional
            Number of elements to draw from the population.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Sequence[str] or None
            Sampled elements without replacement. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Use Faker's default string population when elements is omitted.
        Faker formatter: ``random_sample``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomUppercaseLetter(self, *, prob: float = ...) -> str | None:
        """Generate a random uppercase letter.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            One uppercase ASCII letter. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_uppercase_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomizeNbElements(
        self,
        number: int = ...,
        le: bool = ...,
        ge: bool = ...,
        min: int | None = ...,
        max: int | None = ...,
        *,
        prob: float = ...,
    ) -> int | None:
        """Vary a target count within the selected limits.

        Parameters
        ----------
        number : int, optional
            Target count around which to vary the result.
        le : bool, optional
            Cap the randomized count at the target.
        ge : bool, optional
            Keep the randomized count at or above the target.
        min : int or None, optional
            Inclusive lower bound for the generated value.
        max : int or None, optional
            Inclusive upper bound for the generated value.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Count near the target within the requested bounds. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``randomize_nb_elements``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def secondaryAddress(self, *, prob: float = ...) -> str | None:
        """Generate a secondary address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Secondary address for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``secondary_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def state(self, *, prob: float = ...) -> str | None:
        """Generate a state.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            State for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def stateAbbr(
        self,
        include_territories: bool = ...,
        include_freely_associated_states: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Select a state or territory abbreviation.

        Parameters
        ----------
        include_territories : bool, optional
            If True, territories will be included. If False, US territories will be
            excluded.
        include_freely_associated_states : bool, optional
            If True, freely-associated states will be included. If False, sovereign
            states in free association with the US will be excluded.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Abbreviation of a state or eligible territory. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``state_abbr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetAddress(self, *, prob: float = ...) -> str | None:
        """Generate a street address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street name and building number in local address order. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetName(self, *, prob: float = ...) -> str | None:
        """Generate a street name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a street suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zipcode(self, *, prob: float = ...) -> str | None:
        """Generate a sample ZIP code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            ZIP code formatted for the selected region. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``zipcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zipcodeInState(
        self,
        state_abbr: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Select a ZIP code within the requested state.

        Parameters
        ----------
        state_abbr : str or None, optional
            State abbreviation used to select localized address data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code assigned to the requested state. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``zipcode_in_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zipcodePlus4(self, *, prob: float = ...) -> str | None:
        """Generate a ZIP code with a four-digit extension.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            ZIP code with a four-digit delivery extension. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``zipcode_plus4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlate(self, *, prob: float = ...) -> str | None:
        """Generate a license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            License plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vin(self, *, prob: float = ...) -> str | None:
        """Generate a vehicle identification number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Vehicle identification number. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``vin``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def aba(self, *, prob: float = ...) -> str | None:
        """Generate an ABA routing number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Bank routing number in ABA format. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``aba``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bank(self, *, prob: float = ...) -> str | None:
        """Generate a bank name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Bank name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``bank``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bankCountry(self, *, prob: float = ...) -> str | None:
        """Generate a country associated with a bank.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Country associated with the localized bank data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``bank_country``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bban(self, *, prob: float = ...) -> str | None:
        """Generate a national bank account number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Account identifier in the national banking format. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``bban``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def iban(self, *, prob: float = ...) -> str | None:
        """Generate an international bank account number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Bank account number formatted with a country code and check digits.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``iban``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def swift(
        self,
        length: int | None = ...,
        primary: bool = ...,
        use_dataset: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a SWIFT bank code.

        Parameters
        ----------
        length : int or None, optional
            Number of characters in the SWIFT code.
        primary : bool, optional
            Use the primary office code for the branch segment.
        use_dataset : bool, optional
            Select a code from the available SWIFT dataset.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            SWIFT bank identifier with the selected length and branch policy. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``swift``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def swift11(
        self,
        primary: bool = ...,
        use_dataset: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate an eleven-character SWIFT code.

        Parameters
        ----------
        primary : bool, optional
            Use the primary office code for the branch segment.
        use_dataset : bool, optional
            Select a code from the available SWIFT dataset.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Eleven-character SWIFT identifier including a branch code. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``swift11``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def swift8(self, use_dataset: bool = ..., *, prob: float = ...) -> str | None:
        """Generate an eight-character SWIFT code.

        Parameters
        ----------
        use_dataset : bool, optional
            Select a code from the available SWIFT dataset.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Eight-character SWIFT bank identifier. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``swift8``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ean(
        self,
        length: int = ...,
        prefixes: tuple[int | str | tuple[int | str, ...], ...] = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a EAN barcode.

        Parameters
        ----------
        length : int, optional
            Number of digits in the EAN.
        prefixes : tuple[int or str or tuple[int or str, ...], ...], optional
            Permitted prefixes for the generated barcode.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A standard EAN barcode including its check digit. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ean``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ean13(
        self,
        prefixes: tuple[int | str | tuple[int | str, ...], ...] = ...,
        leading_zero: bool | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a EAN-13 barcode.

        Parameters
        ----------
        prefixes : tuple[int or str or tuple[int or str, ...], ...], optional
            Permitted prefixes for the generated barcode.
        leading_zero : bool or None, optional
            Force a zero in the first position of the EAN-13 code.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A 13-digit standard EAN barcode including its check digit. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ean13``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ean8(
        self,
        prefixes: tuple[int | str | tuple[int | str, ...], ...] = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a EAN-8 barcode.

        Parameters
        ----------
        prefixes : tuple[int or str or tuple[int or str, ...], ...], optional
            Permitted prefixes for the generated barcode.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A 8-digit standard EAN barcode including its check digit. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ean8``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localizedEan(self, length: int = ..., *, prob: float = ...) -> str | None:
        """Generate a localized EAN barcode.

        Parameters
        ----------
        length : int, optional
            Number of digits in the localized EAN.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A localized EAN barcode including its check digit. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``localized_ean``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localizedEan13(self, *, prob: float = ...) -> str | None:
        """Generate a localized EAN-13 barcode.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A 13-digit localized EAN barcode including its check digit. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``localized_ean13``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localizedEan8(self, *, prob: float = ...) -> str | None:
        """Generate a localized EAN-8 barcode.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A 8-digit localized EAN barcode including its check digit. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``localized_ean8``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def upcA(
        self,
        upc_ae_mode: bool = ...,
        base: str | None = ...,
        number_system_digit: int | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a UPC-A barcode.

        Parameters
        ----------
        upc_ae_mode : bool, optional
            Require a UPC-A code with a corresponding UPC-E representation.
        base : str or None, optional
            Base digits from which to construct the barcode.
        number_system_digit : int or None, optional
            First digit identifying the UPC numbering system.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Twelve-digit UPC-A barcode. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``upc_a``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def upcE(
        self,
        base: str | None = ...,
        number_system_digit: int | None = ...,
        safe_mode: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a UPC-E barcode.

        Parameters
        ----------
        base : str or None, optional
            Base digits from which to construct the barcode.
        number_system_digit : int or None, optional
            First digit identifying the UPC numbering system.
        safe_mode : bool, optional
            Restrict generation to codes with a reversible UPC-A conversion.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Eight-digit UPC-E barcode. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``upc_e``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def color(
        self,
        hue: str | float | int | Sequence[int] | None = ...,
        luminosity: str | None = ...,
        color_format: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a color.

        Parameters
        ----------
        hue : str or float or int or Sequence[int] or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.
        color_format : str, optional
            Output representation for the sampled color.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Color value in the requested representation. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``color``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def colorHsl(
        self,
        hue: str | float | int | Sequence[int] | None = ...,
        luminosity: str | None = ...,
        *,
        prob: float = ...,
    ) -> tuple[int, int, int] | None:
        """Generate HSL color components.

        Parameters
        ----------
        hue : str or float or int or Sequence[int] or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[int, int, int] or None
            Hue, saturation and lightness components. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``color_hsl``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def colorHsv(
        self,
        hue: str | float | int | Sequence[int] | None = ...,
        luminosity: str | None = ...,
        *,
        prob: float = ...,
    ) -> tuple[int, int, int] | None:
        """Generate HSV color components.

        Parameters
        ----------
        hue : str or float or int or Sequence[int] or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[int, int, int] or None
            Hue, saturation and value components. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``color_hsv``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def colorName(self, *, prob: float = ...) -> str | None:
        """Choose a named color.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name drawn from the available color palette. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``color_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def colorRgb(
        self,
        hue: str | float | int | Sequence[int] | None = ...,
        luminosity: str | None = ...,
        *,
        prob: float = ...,
    ) -> tuple[int, int, int] | None:
        """Generate integer RGB color components.

        Parameters
        ----------
        hue : str or float or int or Sequence[int] or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[int, int, int] or None
            Red, green and blue channel values. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``color_rgb``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def colorRgbFloat(
        self,
        hue: str | float | int | Sequence[int] | None = ...,
        luminosity: str | None = ...,
        *,
        prob: float = ...,
    ) -> tuple[float, float, float] | None:
        """Generate normalized RGB color components.

        Parameters
        ----------
        hue : str or float or int or Sequence[int] or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[float, float, float] or None
            Red, green and blue channel values as fractions. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``color_rgb_float``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def hexColor(self, *, prob: float = ...) -> str | None:
        """Generate a hexadecimal color.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            RGB value encoded as hexadecimal text. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``hex_color``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rgbColor(self, *, prob: float = ...) -> str | None:
        """Generate a sample RGB color.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Red, green and blue values formatted as comma-separated text. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``rgb_color``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rgbCssColor(self, *, prob: float = ...) -> str | None:
        """Format an RGB color for a CSS declaration.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            RGB value formatted for use in a CSS rule. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``rgb_css_color``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def safeColorName(self, *, prob: float = ...) -> str | None:
        """Generate a safe color name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            One of the web-safe color names. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``safe_color_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def safeHexColor(self, *, prob: float = ...) -> str | None:
        """Generate a safe hexadecimal color.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Hexadecimal RGB value from the web-safe palette. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``safe_hex_color``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bs(self, *, prob: float = ...) -> str | None:
        """Compose a business phrase from local vocabulary.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Business phrase assembled from localized vocabulary. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``bs``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def catchPhrase(self, *, prob: float = ...) -> str | None:
        """Generate a catch phrase.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Catch phrase for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``catch_phrase``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def company(self, *, prob: float = ...) -> str | None:
        """Generate a company name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companySuffix(self, *, prob: float = ...) -> str | None:
        """Generate a company suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def creditCardExpire(
        self,
        start: datetime.date | datetime.datetime | datetime.timedelta | str | int = ...,
        end: datetime.date | datetime.datetime | datetime.timedelta | str | int = ...,
        date_format: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Select a credit card expiry date.

        Parameters
        ----------
        start : date or datetime or timedelta or str or int, optional
            Earliest expiry date in the sampling interval.
        end : date or datetime or timedelta or str or int, optional
            Latest expiry date in the sampling interval.
        date_format : str, optional
            Strftime format used to render the generated date.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Expiration date in the requested display format. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``credit_card_expire``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def creditCardFull(
        self,
        card_type: CardType | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Format a complete set of test card details.

        Parameters
        ----------
        card_type : CardType or None, optional
            Card category accepted by the native credit-card provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Formatted cardholder, number, expiration and security code. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``credit_card_full``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def creditCardNumber(
        self,
        card_type: CardType | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a credit card number.

        Parameters
        ----------
        card_type : CardType or None, optional
            Card category accepted by the native credit-card provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Test card number matching the selected card scheme. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``credit_card_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def creditCardProvider(
        self,
        card_type: CardType | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a credit card provider.

        Parameters
        ----------
        card_type : CardType or None, optional
            Card category accepted by the native credit-card provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name of the card issuer or network. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``credit_card_provider``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def creditCardSecurityCode(
        self,
        card_type: CardType | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a credit card security code.

        Parameters
        ----------
        card_type : CardType or None, optional
            Card category accepted by the native credit-card provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Test security code matching the selected card scheme. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``credit_card_security_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cryptocurrency(self, *, prob: float = ...) -> tuple[str, str] | None:
        """Select a cryptocurrency code and name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str] or None
            Cryptocurrency code and name. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cryptocurrency``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cryptocurrencyCode(self, *, prob: float = ...) -> str | None:
        """Generate a cryptocurrency code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Ticker symbol of a selected cryptocurrency. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cryptocurrency_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cryptocurrencyName(self, *, prob: float = ...) -> str | None:
        """Generate a cryptocurrency name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name of a selected cryptocurrency. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cryptocurrency_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currency(self, *, prob: float = ...) -> tuple[str, str] | None:
        """Select a currency code and name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str] or None
            Currency code and name. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``currency``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currencyCode(self, *, prob: float = ...) -> str | None:
        """Generate a currency code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Three-letter currency identifier. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``currency_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currencyName(self, *, prob: float = ...) -> str | None:
        """Generate a currency name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Currency name in the selected language. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``currency_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def currencySymbol(
        self,
        code: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Select the symbol associated with a currency code.

        Parameters
        ----------
        code : str or None, optional
            Currency code whose symbol should be returned.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Currency symbol associated with the selected code. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``currency_symbol``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pricetag(self, *, prob: float = ...) -> str | None:
        """Format a price using the local currency.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Price formatted with a currency symbol. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pricetag``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def amPm(self, *, prob: float = ...) -> str | None:
        """Choose a meridiem marker.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Meridiem marker for a twelve-hour clock. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``am_pm``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def century(self, *, prob: float = ...) -> str | None:
        """Generate a century.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A century expressed as text. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``century``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def date(
        self,
        pattern: str = ...,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a date.

        Parameters
        ----------
        pattern : str, optional
            Format of the date (year-month-day by default).
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Date formatted using the selected pattern. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateBetween(
        self,
        start_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        end_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        *,
        prob: float = ...,
    ) -> datetime.date | None:
        """Generate a date within the requested inclusive interval.

        Parameters
        ----------
        start_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        end_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            Calendar date in the selected interval. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_between``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateBetweenDates(
        self,
        date_start: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        date_end: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.date | None:
        """Select a date between two calendar dates.

        Parameters
        ----------
        date_start : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        date_end : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            Calendar date between the supplied endpoints. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_between_dates``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateObject(
        self,
        end_datetime: datetime.datetime | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.date | None:
        """Generate a calendar date.

        Parameters
        ----------
        end_datetime : datetime or None, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            Calendar date up to the requested endpoint. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_object``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateOfBirth(
        self,
        tzinfo: datetime.tzinfo | None = ...,
        minimum_age: int = ...,
        maximum_age: int = ...,
        *,
        prob: float = ...,
    ) -> datetime.date | None:
        """Generate a date of birth.

        Parameters
        ----------
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        minimum_age : int, optional
            Defaults to ``0``.
        maximum_age : int, optional
            Defaults to ``115``.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            Birth date within the requested age limits. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_of_birth``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateThisCentury(
        self,
        before_today: bool = ...,
        after_today: bool = ...,
        *,
        prob: float = ...,
    ) -> datetime.date | None:
        """Select a date within the current century.

        Parameters
        ----------
        before_today : bool, optional
            Include days in current century before today. Defaults to True.
        after_today : bool, optional
            Include days in current century after today. Defaults to False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            Date within the current century and the requested time bounds. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_this_century``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateThisDecade(
        self,
        before_today: bool = ...,
        after_today: bool = ...,
        *,
        prob: float = ...,
    ) -> datetime.date | None:
        """Select a date within the current decade.

        Parameters
        ----------
        before_today : bool, optional
            Include days in current decade before today. Defaults to True.
        after_today : bool, optional
            Include days in current decade after today. Defaults to False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            Date within the current decade and the requested time bounds. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_this_decade``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateThisMonth(
        self,
        before_today: bool = ...,
        after_today: bool = ...,
        *,
        prob: float = ...,
    ) -> datetime.date | None:
        """Select a date within the current month.

        Parameters
        ----------
        before_today : bool, optional
            Include days in current month before today. Defaults to True.
        after_today : bool, optional
            Include days in current month after today. Defaults to False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            Date within the current month and the requested time bounds. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_this_month``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateThisYear(
        self,
        before_today: bool = ...,
        after_today: bool = ...,
        *,
        prob: float = ...,
    ) -> datetime.date | None:
        """Select a date within the current year.

        Parameters
        ----------
        before_today : bool, optional
            Include days in current year before today. Defaults to True.
        after_today : bool, optional
            Include days in current year after today. Defaults to False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            Date within the current year and the requested time bounds. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_this_year``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTime(
        self,
        tzinfo: datetime.tzinfo | None = ...,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.datetime | None:
        """Generate a timestamp.

        Parameters
        ----------
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        datetime or None
            Timestamp bounded by the selected endpoint and time zone. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_time``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeAd(
        self,
        tzinfo: datetime.tzinfo | None = ...,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        start_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.datetime | None:
        """Generate a timestamp in the Common Era.

        Parameters
        ----------
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        start_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        datetime or None
            Timestamp inside the requested calendar interval. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_time_ad``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeBetween(
        self,
        start_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        end_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        tzinfo: datetime.tzinfo | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.datetime | None:
        """Generate a datetime within the requested interval.

        Parameters
        ----------
        start_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        end_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        datetime or None
            Timestamp in the requested date range and time zone. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_time_between``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeBetweenDates(
        self,
        datetime_start: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        datetime_end: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        tzinfo: datetime.tzinfo | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.datetime | None:
        """Select a timestamp between two datetimes.

        Parameters
        ----------
        datetime_start : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        datetime_end : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        datetime or None
            Timestamp between the supplied endpoints. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_time_between_dates``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeThisCentury(
        self,
        before_now: bool = ...,
        after_now: bool = ...,
        tzinfo: datetime.tzinfo | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.datetime | None:
        """Select a timestamp within the current century.

        Parameters
        ----------
        before_now : bool, optional
            Include days in current century before today. Defaults to True.
        after_now : bool, optional
            Include days in current century after today. Defaults to False.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        datetime or None
            Timestamp within the current century and the requested time bounds.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_time_this_century``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeThisDecade(
        self,
        before_now: bool = ...,
        after_now: bool = ...,
        tzinfo: datetime.tzinfo | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.datetime | None:
        """Select a timestamp within the current decade.

        Parameters
        ----------
        before_now : bool, optional
            Include days in current decade before today. Defaults to True.
        after_now : bool, optional
            Include days in current decade after today. Defaults to False.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        datetime or None
            Timestamp within the current decade and the requested time bounds.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_time_this_decade``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeThisMonth(
        self,
        before_now: bool = ...,
        after_now: bool = ...,
        tzinfo: datetime.tzinfo | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.datetime | None:
        """Select a timestamp within the current month.

        Parameters
        ----------
        before_now : bool, optional
            Include days in current month before today. Defaults to True.
        after_now : bool, optional
            Include days in current month after today. Defaults to False.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        datetime or None
            Timestamp within the current month and the requested time bounds. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_time_this_month``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dateTimeThisYear(
        self,
        before_now: bool = ...,
        after_now: bool = ...,
        tzinfo: datetime.tzinfo | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.datetime | None:
        """Select a timestamp within the current year.

        Parameters
        ----------
        before_now : bool, optional
            Include days in current year before today. Defaults to True.
        after_now : bool, optional
            Include days in current year after today. Defaults to False.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        datetime or None
            Timestamp within the current year and the requested time bounds. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``date_time_this_year``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dayOfMonth(self, *, prob: float = ...) -> str | None:
        """Generate a day of the month.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Day number within a month, formatted as text. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``day_of_month``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dayOfWeek(self, *, prob: float = ...) -> str | None:
        """Generate a day of the week.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Day name in the selected language. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``day_of_week``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def futureDate(
        self,
        end_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        *,
        prob: float = ...,
    ) -> datetime.date | None:
        """Generate a future date.

        Parameters
        ----------
        end_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            A date after today and within the selected interval. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``future_date``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def futureDatetime(
        self,
        end_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        tzinfo: datetime.tzinfo | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.datetime | None:
        """Generate a future timestamp.

        Parameters
        ----------
        end_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        datetime or None
            A timestamp between the present and the selected endpoint. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``future_datetime``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def iso8601(
        self,
        tzinfo: datetime.tzinfo | None = ...,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        sep: str = ...,
        timespec: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Format a timestamp in ISO 8601 notation.

        Parameters
        ----------
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        sep : str, optional
            Separator between date and time, defaults to 'T'.
        timespec : str, optional
            Format specifier for the time part, defaults to 'auto' - see
            datetime.isoformat() documentation.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Timestamp formatted according to ISO 8601. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``iso8601``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def month(self, *, prob: float = ...) -> str | None:
        """Generate a month.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Month number formatted as text. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``month``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def monthName(self, *, prob: float = ...) -> str | None:
        """Generate a month name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Month name in the selected language. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``month_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pastDate(
        self,
        start_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        tzinfo: datetime.tzinfo | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.date | None:
        """Generate a past date.

        Parameters
        ----------
        start_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            A date before today and within the selected interval. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``past_date``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pastDatetime(
        self,
        start_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        tzinfo: datetime.tzinfo | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.datetime | None:
        """Generate a past timestamp.

        Parameters
        ----------
        start_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        datetime or None
            A timestamp between the selected starting point and the present. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``past_datetime``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pytimezone(
        self,
        *args: Any,
        prob: float = ...,
        **kwargs: Any,
    ) -> datetime.tzinfo | None:
        """
        Select a Python time zone.

        Parameters
        ----------
        *args : Any
            Positional arguments for selecting a time zone.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.
        **kwargs : Any
            Named options for selecting a time zone.

        Returns
        -------
        tzinfo or None
            Time zone usable as a datetime tzinfo value. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pytimezone``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def time(
        self,
        pattern: str = ...,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a time.

        Parameters
        ----------
        pattern : str, optional
            Format.
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Time of day formatted with the selected pattern. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``time``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def timeDelta(
        self,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.timedelta | None:
        """Generate a duration within the selected interval.

        Parameters
        ----------
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        timedelta or None
            Duration within the requested range. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``time_delta``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def timeObject(
        self,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        *,
        prob: float = ...,
    ) -> datetime.time | None:
        """Generate a time of day.

        Parameters
        ----------
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        time or None
            Time of day represented as a Python time object. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``time_object``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def timeSeries(
        self,
        start_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        end_date: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int = ...,
        precision: float | None = ...,
        distrib: Callable[[datetime.datetime], float] | None = ...,
        tzinfo: datetime.tzinfo | None = ...,
        *,
        prob: float = ...,
    ) -> Iterator[tuple[datetime.datetime, Any]] | None:
        """Generate a sequence of timestamped values.

        Parameters
        ----------
        start_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        end_date : date or datetime or timedelta or str or int, optional
            Date boundary, defaulting to the current date and time.
        precision : float or None, optional
            A float representing the time interval between data points.
        distrib : Callable[[datetime], float] or None, optional
            A callable that accepts a datetime object and returns a value.
        tzinfo : tzinfo or None, optional
            Time zone applied to the generated date or time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Iterator[tuple[datetime, Any]] or None
            Iterator of timestamps and sampled values at the chosen interval. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``time_series``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def timezone(self, *, prob: float = ...) -> str | None:
        """Select a time zone identifier.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Time zone identifier in the configured region. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``timezone``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def unixTime(
        self,
        end_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        start_datetime: datetime.date
        | datetime.datetime
        | datetime.timedelta
        | str
        | int
        | None = ...,
        *,
        prob: float = ...,
    ) -> float | None:
        """Generate a Unix timestamp.

        Parameters
        ----------
        end_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        start_datetime : date or datetime or timedelta or str or int or None, optional
            Date boundary, defaulting to the current date and time.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        float or None
            Seconds since the Unix epoch. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``unix_time``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def year(self, *, prob: float = ...) -> str | None:
        """Generate a year.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Year represented as digits. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``year``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def doi(self, *, prob: float = ...) -> str | None:
        """Generate a sample DOI.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Digital object identifier containing a prefix and suffix. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``doi``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def emoji(self, *, prob: float = ...) -> str | None:
        """Generate an emoji.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            An emoji character from the selected category. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``emoji``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def fileExtension(
        self,
        category: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a file extension.

        Parameters
        ----------
        category : str or None, optional
            File category from which to select a format.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            File extension associated with the chosen category. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``file_extension``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def fileName(
        self,
        category: str | None = ...,
        extension: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a file name.

        Parameters
        ----------
        category : str or None, optional
            File category from which to select a format.
        extension : str or None, optional
            File extension to append to the generated name.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            File name with the requested extension or category. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``file_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def filePath(
        self,
        depth: int = ...,
        category: str | None = ...,
        extension: str | Sequence[str] | None = ...,
        absolute: bool | None = ...,
        file_system_rule: Literal["linux", "windows"] = ...,
        allowed_path_traversal_elements: Sequence[str] | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Build a path to a generated file.

        Parameters
        ----------
        depth : int, optional
            Number of directory levels in the generated path.
        category : str or None, optional
            File category from which to select a format.
        extension : str or Sequence[str] or None, optional
            File extension to append to the generated name.
        absolute : bool or None, optional
            Start the generated path at the filesystem root.
        file_system_rule : Literal['linux', 'windows'], optional
            Filesystem convention used to construct path segments.
        allowed_path_traversal_elements : Sequence[str] or None, optional
            Traversal segments allowed in the generated path.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            File path with the selected depth, category and extension. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``file_path``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mimeType(
        self,
        category: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Select a media type for the requested file category.

        Parameters
        ----------
        category : str or None, optional
            File category from which to select a format.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Media type for a format in the chosen file category. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``mime_type``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def unixDevice(
        self,
        prefix: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Build a Unix device path.

        Parameters
        ----------
        prefix : str or None, optional
            Device path prefix to use before the generated name.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Unix device path using the requested prefix. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``unix_device``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def unixPartition(
        self,
        prefix: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Build a Unix partition path.

        Parameters
        ----------
        prefix : str or None, optional
            Device path prefix to use before the generated name.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Device path including a partition number. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``unix_partition``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def coordinate(
        self,
        center: float | None = ...,
        radius: float | int = ...,
        *,
        prob: float = ...,
    ) -> Decimal | None:
        """Generate a coordinate.

        Parameters
        ----------
        center : float or None, optional
            Center coordinate around which to generate a value.
        radius : float or int, optional
            Distance from the center within which to generate a coordinate.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Decimal or None
            Coordinate sampled around the specified center and radius. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``coordinate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def latitude(self, *, prob: float = ...) -> Decimal | None:
        """Generate a latitude.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Decimal or None
            Latitude in decimal degrees. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``latitude``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def latlng(self, *, prob: float = ...) -> tuple[Decimal, Decimal] | None:
        """Select a latitude and longitude pair.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[Decimal, Decimal] or None
            Latitude and longitude in degrees. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``latlng``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localLatlng(
        self,
        country_code: str = ...,
        coords_only: bool = ...,
        *,
        prob: float = ...,
    ) -> tuple[str, ...] | None:
        """Select geographic data for a location in the selected country.

        Parameters
        ----------
        country_code : str, optional
            Country code used to select the geographic data.
        coords_only : bool, optional
            Return coordinates without the associated location metadata.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, ...] or None
            Coordinates and location metadata for the chosen country. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``local_latlng``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def locationOnLand(
        self,
        coords_only: bool = ...,
        *,
        prob: float = ...,
    ) -> tuple[str, ...] | None:
        """Generate a location on land.

        Parameters
        ----------
        coords_only : bool, optional
            Return coordinates without the associated location metadata.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, ...] or None
            Coordinates on land with optional locality metadata. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``location_on_land``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def longitude(self, *, prob: float = ...) -> Decimal | None:
        """Generate a longitude.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Decimal or None
            Longitude in decimal degrees. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``longitude``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def asciiCompanyEmail(self, *, prob: float = ...) -> str | None:
        """Generate a sample ASCII company email.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            ASCII email address associated with a generated company. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ascii_company_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def asciiEmail(self, *, prob: float = ...) -> str | None:
        """Generate a sample ASCII email address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Email address using only ASCII characters. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ascii_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def asciiFreeEmail(self, *, prob: float = ...) -> str | None:
        """Generate a sample ASCII free email.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            ASCII address at a free email provider. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ascii_free_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def asciiSafeEmail(self, *, prob: float = ...) -> str | None:
        """Generate a sample ASCII safe email.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            ASCII address using a reserved example domain. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ascii_safe_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyEmail(self, *, prob: float = ...) -> str | None:
        """Generate a company email.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Email address at a generated company domain. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dga(
        self,
        year: int | None = ...,
        month: int | None = ...,
        day: int | None = ...,
        tld: str | None = ...,
        length: int | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a domain from calendar inputs.

        Parameters
        ----------
        year : int or None, optional
            Year used to seed the domain algorithm.
        month : int or None, optional
            Calendar month used to seed the domain algorithm.
        day : int or None, optional
            Day of the month used to seed the domain algorithm.
        tld : str or None, optional
            Top-level domain for the generated host.
        length : int or None, optional
            Length of the generated domain label.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Domain name derived from the supplied calendar inputs. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``dga``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def domainName(self, levels: int = ..., *, prob: float = ...) -> str | None:
        """Generate a domain name.

        Parameters
        ----------
        levels : int, optional
            Number of domain-name levels to generate.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Domain composed from the selected number of labels and suffix. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``domain_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def domainWord(self, *, prob: float = ...) -> str | None:
        """Generate a domain word.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Word suitable for use in a hostname label. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``domain_word``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def email(
        self,
        safe: bool = ...,
        domain: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate an email address using the configured locale.

        Parameters
        ----------
        safe : bool, optional
            Restrict the address to a reserved example domain.
        domain : str or None, optional
            Domain to use after the at sign.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Email address using the requested domain policy. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def freeEmail(self, *, prob: float = ...) -> str | None:
        """Generate a free email.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Email address at a free email provider. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``free_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def freeEmailDomain(self, *, prob: float = ...) -> str | None:
        """Generate a free email domain.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Domain of a free email provider. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``free_email_domain``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def hostname(self, levels: int = ..., *, prob: float = ...) -> str | None:
        """Generate a hostname.

        Parameters
        ----------
        levels : int, optional
            Number of domain-name levels to generate.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Host label combined with a generated domain. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``hostname``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def httpMethod(self, *, prob: float = ...) -> str | None:
        """Generate a sample HTTP method.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            HTTP request method token. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``http_method``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def httpStatusCode(
        self,
        include_unassigned: bool = ...,
        *,
        prob: float = ...,
    ) -> int | None:
        """Generate a sample HTTP status code.

        Parameters
        ----------
        include_unassigned : bool, optional
            Whether to include status codes which have not yet been assigned or are
            unused.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Three-digit HTTP response status code. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``http_status_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ianaId(self, *, prob: float = ...) -> str | None:
        """Generate a sample IANA ID.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Identifier formatted for an IANA record. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``iana_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def imageUrl(
        self,
        width: int | None = ...,
        height: int | None = ...,
        placeholder_url: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Build a placeholder image URL.

        Parameters
        ----------
        width : int or None, optional
            Optional image width.
        height : int or None, optional
            Optional image height.
        placeholder_url : str or None, optional
            Optional template string of image URLs from custom placeholder service.
            String must contain ``{width}`` and ``{height}`` placeholders, eg:
            ``https:/example.com/{width}/{height}``.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            URL for a placeholder image of the requested size. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``image_url``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ipv4(
        self,
        network: bool = ...,
        address_class: str | None = ...,
        private: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate an IPv4 address or network.

        Parameters
        ----------
        network : bool, optional
            Network address.
        address_class : str or None, optional
            IPv4 address class (a, b, or c).
        private : str or None, optional
            Public or private.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            IPv4 address or network in dotted decimal notation. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ipv4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ipv4NetworkClass(self, *, prob: float = ...) -> str | None:
        """Generate an IPv4 network class.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            IPv4 network class. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ipv4_network_class``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ipv4Private(
        self,
        network: bool = ...,
        address_class: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Select a private IPv4 address.

        Parameters
        ----------
        network : bool, optional
            Network address.
        address_class : str or None, optional
            IPv4 address class (a, b, or c).
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Address in a private IPv4 range. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ipv4_private``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ipv4Public(
        self,
        network: bool = ...,
        address_class: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Select a public IPv4 address.

        Parameters
        ----------
        network : bool, optional
            Network address.
        address_class : str or None, optional
            IPv4 address class (a, b, or c).
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Address in the public IPv4 range. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ipv4_public``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ipv6(self, network: bool = ..., *, prob: float = ...) -> str | None:
        """Generate an IPv6 address or network.

        Parameters
        ----------
        network : bool, optional
            Return a network specification instead of a host address.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            IPv6 address or network in hexadecimal notation. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ipv6``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def macAddress(
        self,
        multicast: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a sample MAC address.

        Parameters
        ----------
        multicast : bool, optional
            Multicast address.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Hardware address in MAC notation. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``mac_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nicHandle(self, suffix: str = ..., *, prob: float = ...) -> str | None:
        """Generate a sample NIC handle.

        Parameters
        ----------
        suffix : str, optional
            Suffix appended to each network contact handle.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Network contact identifier with the requested suffix. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``nic_handle``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nicHandles(
        self,
        count: int = ...,
        suffix: str = ...,
        *,
        prob: float = ...,
    ) -> list[str] | None:
        """Generate NIC handles.

        Parameters
        ----------
        count : int, optional
            Number of records to generate.
        suffix : str, optional
            Suffix appended to each network contact handle.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            List of network contact identifiers with the requested suffix. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``nic_handles``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def portNumber(
        self,
        is_system: bool = ...,
        is_user: bool = ...,
        is_dynamic: bool = ...,
        *,
        prob: float = ...,
    ) -> int | None:
        """Generate a port number.

        Parameters
        ----------
        is_system : bool, optional
            System or well-known ports.
        is_user : bool, optional
            User or registered ports.
        is_dynamic : bool, optional
            Dynamic / private / ephemeral ports.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Port number from the selected range. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``port_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ripeId(self, *, prob: float = ...) -> str | None:
        """Generate a sample RIPE ID.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Network registry identifier in RIPE format. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ripe_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def safeDomainName(self, *, prob: float = ...) -> str | None:
        """Generate a safe domain name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Domain reserved for use in examples. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``safe_domain_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def safeEmail(self, *, prob: float = ...) -> str | None:
        """Generate a safe email.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Email address at a reserved example domain. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``safe_email``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def slug(self, value: str | None = ..., *, prob: float = ...) -> str | None:
        """Normalize text into a URL slug.

        Parameters
        ----------
        value : str or None, optional
            Source text to normalize into a URL slug.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            URL-safe representation of the supplied or generated text. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``slug``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tld(self, *, prob: float = ...) -> str | None:
        """Generate a top-level domain.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Top-level domain suffix. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``tld``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def uri(
        self,
        schemes: list[str] | None = ...,
        deep: int | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a sample URI.

        Parameters
        ----------
        schemes : list[str] or None, optional
            A list of strings to use as schemes, one will chosen randomly. If None,
            it will generate http and https uris. Passing an empty list will result
            in schemeless uri generation like "://domain.com/index.html".
        deep : int or None, optional
            An integer specifying how many path components the URI should have..
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            URI assembled from the chosen scheme, host and path. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uri``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def uriExtension(self, *, prob: float = ...) -> str | None:
        """Generate a sample URI extension.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            File extension suitable for a URI path. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uri_extension``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def uriPage(self, *, prob: float = ...) -> str | None:
        """Generate a sample URI page.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Page name suitable for a URI path. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uri_page``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def uriPath(self, deep: int | None = ..., *, prob: float = ...) -> str | None:
        """Generate a sample URI path.

        Parameters
        ----------
        deep : int or None, optional
            Number of nested segments in the URI path.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            URI path containing the requested number of segments. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uri_path``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def url(
        self,
        schemes: list[str] | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a URL.

        Parameters
        ----------
        schemes : list[str] or None, optional
            A list of strings to use as schemes, one will chosen randomly. If None,
            it will generate http and https urls. Passing an empty list will result
            in schemeless url generation like "://domain.com".
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            URL assembled from the requested scheme and domain. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``url``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def userName(self, *, prob: float = ...) -> str | None:
        """Generate a username.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Username derived from the configured name patterns. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``user_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def isbn10(self, separator: str = ..., *, prob: float = ...) -> str | None:
        """Generate a sample ISBN-10.

        Parameters
        ----------
        separator : str, optional
            Separator used to format the generated identifier.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Ten-digit book identifier including its check character. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``isbn10``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def isbn13(self, separator: str = ..., *, prob: float = ...) -> str | None:
        """Generate a sample ISBN-13.

        Parameters
        ----------
        separator : str, optional
            Separator used to format the generated identifier.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Thirteen-digit book identifier including its check digit. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``isbn13``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def job(self, *, prob: float = ...) -> str | None:
        """Generate a job title.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Job for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``job``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jobFemale(self, *, prob: float = ...) -> str | None:
        """Select a job title from the female name data.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Job title drawn from the female locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``job_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jobMale(self, *, prob: float = ...) -> str | None:
        """Select a job title from the male name data.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Job title drawn from the male locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``job_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def getWordsList(
        self,
        part_of_speech: str | None = ...,
        ext_word_list: Sequence[str] | None = ...,
        *,
        prob: float = ...,
    ) -> list[str] | None:
        """Return the word list used by the locale.

        Parameters
        ----------
        part_of_speech : str or None, optional
            Part-of-speech category supported by the locale's provider.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            Word population used for subsequent sampling. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``get_words_list``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def paragraph(
        self,
        nb_sentences: int = ...,
        variable_nb_sentences: bool = ...,
        ext_word_list: Sequence[str] | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a paragraph.

        Parameters
        ----------
        nb_sentences : int, optional
            Requested number of sentences before any size variation.
        variable_nb_sentences : bool, optional
            Vary the number of sentences around nb_sentences.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Paragraph assembled from generated sentences. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``paragraph``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def paragraphs(
        self,
        nb: int = ...,
        ext_word_list: Sequence[str] | None = ...,
        *,
        prob: float = ...,
    ) -> list[str] | None:
        """Generate paragraphs.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            List of independently generated paragraphs. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``paragraphs``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sentence(
        self,
        nb_words: int = ...,
        variable_nb_words: bool = ...,
        ext_word_list: Sequence[str] | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a sentence.

        Parameters
        ----------
        nb_words : int, optional
            Requested number of words before any size variation.
        variable_nb_words : bool, optional
            Vary the number of words around nb_words.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Sentence composed from the selected word population. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sentence``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sentences(
        self,
        nb: int = ...,
        ext_word_list: Sequence[str] | None = ...,
        *,
        prob: float = ...,
    ) -> list[str] | None:
        """Generate sentences.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            List of sentences drawn from the selected vocabulary. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sentences``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def text(
        self,
        max_nb_chars: int = ...,
        ext_word_list: Sequence[str] | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate localized text within the requested character limit.

        Parameters
        ----------
        max_nb_chars : int, optional
            Maximum length of the generated text, including whitespace.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Localized prose within the requested character limit. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``text``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def texts(
        self,
        nb_texts: int = ...,
        max_nb_chars: int = ...,
        ext_word_list: Sequence[str] | None = ...,
        *,
        prob: float = ...,
    ) -> list[str] | None:
        """Generate texts.

        Parameters
        ----------
        nb_texts : int, optional
            Number of text blocks to generate.
        max_nb_chars : int, optional
            Maximum length of the generated text, including whitespace.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            List of text passages that respect the requested length limit. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``texts``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def word(
        self,
        part_of_speech: str | None = ...,
        ext_word_list: Sequence[str] | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a word.

        Parameters
        ----------
        part_of_speech : str or None, optional
            Part-of-speech category supported by the locale's provider.
        ext_word_list : Sequence[str] or None, optional
            Replacement word population used instead of locale data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Word drawn from the supplied vocabulary or the locale data. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``word``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def words(
        self,
        nb: int = ...,
        ext_word_list: list[str] | None = ...,
        part_of_speech: str | None = ...,
        unique: bool = ...,
        *,
        prob: float = ...,
    ) -> list[str] | None:
        """Generate words.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.
        ext_word_list : list[str] or None, optional
            Replacement word population used instead of locale data.
        part_of_speech : str or None, optional
            Part-of-speech category supported by the locale's provider.
        unique : bool, optional
            Require distinct elements within the generated sample.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            Words sampled with the selected size and uniqueness policy. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``words``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def binary(self, length: int = ..., *, prob: float = ...) -> bytes | None:
        """Generate a binary.

        Parameters
        ----------
        length : int, optional
            Number of bytes to produce.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            Random bytes of the requested length. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``binary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def boolean(
        self,
        chance_of_getting_true: int = ...,
        *,
        prob: float = ...,
    ) -> bool | None:
        """Generate a boolean with the requested probability of being true.

        Parameters
        ----------
        chance_of_getting_true : int, optional
            Percentage probability of returning True.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bool or None
            Boolean sampled with the requested probability of true. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``boolean``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def csv(
        self,
        header: Sequence[str] | None = ...,
        data_columns: tuple[str, str] = ...,
        num_rows: int = ...,
        include_row_ids: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Serialize generated records as CSV.

        Parameters
        ----------
        header : Sequence[str] or None, optional
            Include a row of column names in the output.
        data_columns : tuple[str, str], optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of generated data rows.
        include_row_ids : bool, optional
            Include a row identifier in the generated output.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Comma-separated rows in the requested column layout. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``csv``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dsv(
        self,
        dialect: str = ...,
        header: Sequence[str] | None = ...,
        data_columns: tuple[str, str] = ...,
        num_rows: int = ...,
        include_row_ids: bool = ...,
        *,
        prob: float = ...,
        **fmtparams: Any,
    ) -> str | None:
        """Serialize generated records as DSV.

        Parameters
        ----------
        dialect : str, optional
            CSV dialect used to quote and separate fields.
        header : Sequence[str] or None, optional
            Include a row of column names in the output.
        data_columns : tuple[str, str], optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of generated data rows.
        include_row_ids : bool, optional
            Include a row identifier in the generated output.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.
        **fmtparams : Any
            Formatting options forwarded to the native CSV writer.

        Returns
        -------
        str or None
            Delimited rows serialized with the selected dialect. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``dsv``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def fixedWidth(
        self,
        data_columns: list[tuple[int, str] | tuple[int, str, dict[str, Any]]]
        | None = ...,
        num_rows: int = ...,
        align: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Serialize records into fixed-width columns.

        Parameters
        ----------
        data_columns : list or None, optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of rows the generator will yield.
        align : str, optional
            Positioning of the value. (left, middle, right).
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Text records with fixed-width columns. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``fixed_width``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def image(
        self,
        size: tuple[int, int] = ...,
        image_format: str = ...,
        hue: int | Sequence[int] | str | None = ...,
        luminosity: str | None = ...,
        *,
        prob: float = ...,
    ) -> bytes | None:
        """Generate an image.

        Parameters
        ----------
        size : tuple[int, int], optional
            Width and height of the generated image in pixels.
        image_format : str, optional
            Image encoding supported by the native image provider.
        hue : int or Sequence[int] or str or None, optional
            Hue or palette from which to select a color.
        luminosity : str or None, optional
            Brightness category for the selected color.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            Image bytes encoded in the requested format and dimensions. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``image``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def json(
        self,
        data_columns: list | None = ...,
        num_rows: int = ...,
        indent: int | None = ...,
        cls: type[encoder.JSONEncoder] | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Serialize generated records as JSON.

        Parameters
        ----------
        data_columns : list or None, optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of rows the returned.
        indent : int or None, optional
            Number of spaces to indent the fields.
        cls : type[encoder.JSONEncoder] or None, optional
            Optional json encoder to use for non-standard objects such as datetimes.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            JSON text containing the generated rows. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``json``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jsonBytes(
        self,
        data_columns: list | None = ...,
        num_rows: int = ...,
        indent: int | None = ...,
        cls: type[encoder.JSONEncoder] | None = ...,
        *,
        prob: float = ...,
    ) -> bytes | None:
        """Serialize generated records as JSON bytes.

        Parameters
        ----------
        data_columns : list or None, optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of generated data rows.
        indent : int or None, optional
            Indentation level for nested JSON elements.
        cls : type[encoder.JSONEncoder] or None, optional
            Encoder class for serializing the generated records.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            Encoded JSON document for the generated records. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``json_bytes``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def md5(self, *, prob: float = ...) -> str | None:
        """Compute an MD5 digest of generated data.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Digest encoded as hexadecimal text. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``md5``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def md5(self, raw_output: Literal[True], *, prob: float = ...) -> bytes | None:
        """Compute an MD5 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[True]
            Return digest bytes when True, or hexadecimal text when False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            Raw digest bytes. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``md5``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def md5(self, raw_output: Literal[False], *, prob: float = ...) -> str | None:
        """Compute an MD5 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[False]
            Return digest bytes when True, or hexadecimal text when False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Digest encoded as hexadecimal text. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``md5``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nullBoolean(self, *, prob: float = ...) -> bool | None:
        """Select a boolean value or None.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bool or None
            Boolean or None selected by the provider. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``null_boolean``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def password(
        self,
        length: int = ...,
        special_chars: bool = ...,
        digits: bool = ...,
        upper_case: bool = ...,
        lower_case: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a test password from the selected character categories.

        Parameters
        ----------
        length : int, optional
            Number of characters in the password.
        special_chars : bool, optional
            Include special characters in the password alphabet.
        digits : bool, optional
            Number of digits in the generated integer.
        upper_case : bool, optional
            Include uppercase letters in the password alphabet.
        lower_case : bool, optional
            Include lowercase letters in the password alphabet.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Test string drawn from the enabled character categories. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``password``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def psv(
        self,
        header: Sequence[str] | None = ...,
        data_columns: tuple[str, str] = ...,
        num_rows: int = ...,
        include_row_ids: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Serialize generated records as PSV.

        Parameters
        ----------
        header : Sequence[str] or None, optional
            Include a row of column names in the output.
        data_columns : tuple[str, str], optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of generated data rows.
        include_row_ids : bool, optional
            Include a row identifier in the generated output.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Pipe-separated records. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``psv``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha1(self, *, prob: float = ...) -> str | None:
        """Compute a SHA-1 digest of generated data.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Digest encoded as hexadecimal text. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sha1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha1(
        self,
        raw_output: Literal[True],
        *,
        prob: float = ...,
    ) -> bytes | None:
        """Compute a SHA-1 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[True]
            Return digest bytes when True, or hexadecimal text when False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            Raw digest bytes. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sha1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha1(self, raw_output: Literal[False], *, prob: float = ...) -> str | None:
        """Compute a SHA-1 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[False]
            Return digest bytes when True, or hexadecimal text when False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Digest encoded as hexadecimal text. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sha1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha256(self, *, prob: float = ...) -> str | None:
        """Compute a SHA-256 digest of generated data.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Digest encoded as hexadecimal text. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sha256``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha256(
        self,
        raw_output: Literal[True],
        *,
        prob: float = ...,
    ) -> bytes | None:
        """Compute a SHA-256 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[True]
            Return digest bytes when True, or hexadecimal text when False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            Raw digest bytes. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sha256``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def sha256(
        self,
        raw_output: Literal[False],
        *,
        prob: float = ...,
    ) -> str | None:
        """Compute a SHA-256 digest of generated data.

        Parameters
        ----------
        raw_output : Literal[False]
            Return digest bytes when True, or hexadecimal text when False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Digest encoded as hexadecimal text. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sha256``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tar(
        self,
        uncompressed_size: int = ...,
        num_files: int = ...,
        min_file_size: int = ...,
        compression: str | None = ...,
        *,
        prob: float = ...,
    ) -> bytes | None:
        """Build a TAR archive with generated file contents.

        Parameters
        ----------
        uncompressed_size : int, optional
            Target size in bytes before compression.
        num_files : int, optional
            Number of files to include in the generated archive.
        min_file_size : int, optional
            Minimum size of an individual archive member in bytes.
        compression : str or None, optional
            Compression method used to write the archive.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            Archive bytes containing the generated files. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``tar``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tsv(
        self,
        header: Sequence[str] | None = ...,
        data_columns: tuple[str, str] = ...,
        num_rows: int = ...,
        include_row_ids: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Serialize generated records as TSV.

        Parameters
        ----------
        header : Sequence[str] or None, optional
            Include a row of column names in the output.
        data_columns : tuple[str, str], optional
            Column names and formatters used to generate each row.
        num_rows : int, optional
            Number of generated data rows.
        include_row_ids : bool, optional
            Include a row identifier in the generated output.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Tab-separated records. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``tsv``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid1(self, *, prob: float = ...) -> str | None:
        """Generate a version 1 UUID in the requested representation.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Version 1 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid1(self, cast_to: None, *, prob: float = ...) -> UUID | None:
        """Generate a version 1 UUID in the requested representation.

        Parameters
        ----------
        cast_to : None
            UUID conversion function. None keeps the UUID object.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        UUID or None
            Version 1 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid1(
        self,
        cast_to: Callable[[UUID], str],
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a version 1 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], str]
            UUID conversion function. None keeps the UUID object.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Version 1 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid1(
        self,
        cast_to: Callable[[UUID], bytes],
        *,
        prob: float = ...,
    ) -> bytes | None:
        """Generate a version 1 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], bytes]
            UUID conversion function. None keeps the UUID object.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            Version 1 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid1``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid4(self, *, prob: float = ...) -> str | None:
        """Generate a version 4 UUID in the requested representation.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Version 4 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid4(self, cast_to: None, *, prob: float = ...) -> UUID | None:
        """Generate a version 4 UUID in the requested representation.

        Parameters
        ----------
        cast_to : None
            UUID conversion function. None keeps the UUID object.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        UUID or None
            Version 4 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid4(
        self,
        cast_to: Callable[[UUID], str],
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a version 4 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], str]
            UUID conversion function. None keeps the UUID object.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Version 4 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid4(
        self,
        cast_to: Callable[[UUID], bytes],
        *,
        prob: float = ...,
    ) -> bytes | None:
        """Generate a version 4 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], bytes]
            UUID conversion function. None keeps the UUID object.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            Version 4 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid4``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid7(self, *, prob: float = ...) -> str | None:
        """Generate a version 7 UUID in the requested representation.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Version 7 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid7``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid7(self, cast_to: None, *, prob: float = ...) -> UUID | None:
        """Generate a version 7 UUID in the requested representation.

        Parameters
        ----------
        cast_to : None
            UUID conversion function. None keeps the UUID object.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        UUID or None
            Version 7 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid7``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid7(
        self,
        cast_to: Callable[[UUID], str],
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a version 7 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], str]
            UUID conversion function. None keeps the UUID object.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Version 7 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid7``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    @overload
    def uuid7(
        self,
        cast_to: Callable[[UUID], bytes],
        *,
        prob: float = ...,
    ) -> bytes | None:
        """Generate a version 7 UUID in the requested representation.

        Parameters
        ----------
        cast_to : Callable[[UUID], bytes]
            UUID conversion function. None keeps the UUID object.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            Version 7 UUID converted to the selected representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uuid7``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def xml(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Serialize generated records as XML.

        Parameters
        ----------
        nb_elements : int, optional
            Number of elements for dictionary.
        variable_nb_elements : bool, optional
            Is use variable number of elements for dictionary.
        value_types : list[type] or tuple[type, ...] or None, optional
            Type of dictionary values.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            XML document containing the generated records. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``xml``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zip(
        self,
        uncompressed_size: int = ...,
        num_files: int = ...,
        min_file_size: int = ...,
        compression: str | None = ...,
        *,
        prob: float = ...,
    ) -> bytes | None:
        """Build a ZIP archive with generated file contents.

        Parameters
        ----------
        uncompressed_size : int, optional
            Target size in bytes before compression.
        num_files : int, optional
            Number of files to include in the generated archive.
        min_file_size : int, optional
            Minimum size of an individual archive member in bytes.
        compression : str or None, optional
            Compression method used to write the archive.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bytes or None
            ZIP archive bytes containing the generated files. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``zip``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportDates(
        self,
        birthday: datetime.date = ...,
        *,
        prob: float = ...,
    ) -> tuple[str, str, str] | None:
        """Generate passport dates.

        Parameters
        ----------
        birthday : date, optional
            Date of birth used to calculate passport validity dates.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str, str] or None
            Formatted birth, issue and expiration dates. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``passport_dates``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportDob(self, *, prob: float = ...) -> datetime.date | None:
        """Generate a birth date for a passport holder.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        date or None
            Birth date for the passport holder. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``passport_dob``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportFull(self, *, prob: float = ...) -> str | None:
        """Generate a complete set of passport details.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Formatted details for a generated passport holder. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``passport_full``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportGender(
        self,
        seed: int = ...,
        *,
        prob: float = ...,
    ) -> Literal["M", "F", "X"] | None:
        """Generate a passport gender.

        Parameters
        ----------
        seed : int, optional
            Input used to select the passport gender marker.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Literal['M', 'F', 'X'] or None
            Gender marker used in the passport record. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``passport_gender``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportNumber(self, *, prob: float = ...) -> str | None:
        """Generate a passport number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Passport number in the applicable issuing format. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``passport_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def passportOwner(
        self,
        gender: Literal["M", "F", "X"] = ...,
        *,
        prob: float = ...,
    ) -> tuple[str, str] | None:
        """Select a name for a passport holder.

        Parameters
        ----------
        gender : Literal['M', 'F', 'X'], optional
            Gender category used to select the name.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str] or None
            Name components for the passport holder. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``passport_owner``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstName(self, *, prob: float = ...) -> str | None:
        """Generate a localized first name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Given name selected from the active locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemale(self, *, prob: float = ...) -> str | None:
        """Generate a first name from the locale's female name data.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Given name selected from the female name data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMale(self, *, prob: float = ...) -> str | None:
        """Generate a first name from the locale's male name data.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Given name selected from the male name data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameNonbinary(self, *, prob: float = ...) -> str | None:
        """Generate a first name from the locale's nonbinary data.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Given name selected from the nonbinary name data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_nonbinary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def languageName(self, *, prob: float = ...) -> str | None:
        """Generate a language name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Language name in the selected locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``language_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastName(self, *, prob: float = ...) -> str | None:
        """Generate a localized last name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Family name selected from the active locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameFemale(self, *, prob: float = ...) -> str | None:
        """Generate a female family name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Family name drawn from the female locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameMale(self, *, prob: float = ...) -> str | None:
        """Generate a male family name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Family name drawn from the male locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameNonbinary(self, *, prob: float = ...) -> str | None:
        """Generate a nonbinary family name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Family name drawn from the nonbinary locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_nonbinary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def name(self, *, prob: float = ...) -> str | None:
        """Generate a localized full name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Full name in the naming order of the selected locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nameFemale(self, *, prob: float = ...) -> str | None:
        """Generate a female name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Full name drawn from the female locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nameMale(self, *, prob: float = ...) -> str | None:
        """Generate a male name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Full name drawn from the male locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nameNonbinary(self, *, prob: float = ...) -> str | None:
        """Generate a nonbinary name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Full name drawn from the nonbinary locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``name_nonbinary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def prefix(self, *, prob: float = ...) -> str | None:
        """Generate a prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Prefix for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def prefixFemale(self, *, prob: float = ...) -> str | None:
        """Generate a female prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name prefix drawn from the female locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``prefix_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def prefixMale(self, *, prob: float = ...) -> str | None:
        """Generate a male prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name prefix drawn from the male locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``prefix_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def prefixNonbinary(self, *, prob: float = ...) -> str | None:
        """Generate a nonbinary prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name prefix drawn from the nonbinary locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``prefix_nonbinary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def suffix(self, *, prob: float = ...) -> str | None:
        """Generate a suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Suffix for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def suffixFemale(self, *, prob: float = ...) -> str | None:
        """Generate a female suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name suffix drawn from the female locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``suffix_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def suffixMale(self, *, prob: float = ...) -> str | None:
        """Generate a male suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name suffix drawn from the male locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``suffix_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def suffixNonbinary(self, *, prob: float = ...) -> str | None:
        """Generate a nonbinary suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name suffix drawn from the nonbinary locale data. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``suffix_nonbinary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def countryCallingCode(self, *, prob: float = ...) -> str | None:
        """Select an international dialing prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            International dialing prefix including the country code. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``country_calling_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def msisdn(self, *, prob: float = ...) -> str | None:
        """Generate a mobile subscriber number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Mobile subscriber number formatted as digits. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``msisdn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def phoneNumber(self, *, prob: float = ...) -> str | None:
        """Generate a phone number formatted for the configured locale.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Phone number in the local dialing format. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``phone_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def profile(
        self,
        fields: list[str] | None = ...,
        sex: Literal["M", "F", "X"] | None = ...,
        *,
        prob: float = ...,
    ) -> dict[str, str | tuple[Decimal, Decimal] | list[str] | datetime.date] | None:
        """Generate a profile.

        Parameters
        ----------
        fields : list[str] or None, optional
            Profile field names to include in the result.
        sex : Literal['M', 'F', 'X'] or None, optional
            Sex category used when generating the record.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        dict or None
            Profile fields selected from a generated identity. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``profile``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def simpleProfile(
        self,
        sex: Literal["M", "F", "X"] | None = ...,
        *,
        prob: float = ...,
    ) -> dict[str, str | datetime.date | Literal["M", "F", "X"]] | None:
        """Generate a simple profile.

        Parameters
        ----------
        sex : Literal['M', 'F', 'X'] or None, optional
            Sex category used when generating the record.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        dict[str, str or date or Literal['M', 'F', 'X']] or None
            Basic identity and contact details. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``simple_profile``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def enum(self, enum_cls: type[TEnum], *, prob: float = ...) -> TEnum | None:
        """Select a random member of the supplied enum class.

        Parameters
        ----------
        enum_cls : type[TEnum]
            The `Enum` type to produce the value for.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        TEnum or None
            Member of the supplied enumeration. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``enum``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pybool(
        self,
        truth_probability: int = ...,
        *,
        prob: float = ...,
    ) -> bool | None:
        """Generate a boolean with the requested probability of being true.

        Parameters
        ----------
        truth_probability : int, optional
            Probability of generating a `True` value. Must be between `0` and `100`
            inclusive'.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bool or None
            Boolean sampled with the specified truth probability. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pybool``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pydecimal(
        self,
        left_digits: int | None = ...,
        right_digits: int | None = ...,
        positive: bool | None = ...,
        min_value: float | int | Decimal | None = ...,
        max_value: float | int | Decimal | None = ...,
        *,
        prob: float = ...,
    ) -> Decimal | None:
        """Generate a decimal within the requested digit and value limits.

        Parameters
        ----------
        left_digits : int or None, optional
            Maximum number of digits before the decimal separator.
        right_digits : int or None, optional
            Maximum number of digits after the decimal separator.
        positive : bool or None, optional
            Restrict the generated number to positive values when True.
        min_value : float or int or Decimal or None, optional
            Lower numeric bound interpreted by the native provider.
        max_value : float or int or Decimal or None, optional
            Upper numeric bound interpreted by the native provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Decimal or None
            Decimal value with the selected precision and bounds. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pydecimal``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pydict(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
        *,
        prob: float = ...,
    ) -> dict[Any, Any] | None:
        """Generate a Python dictionary with the selected constraints.

        Parameters
        ----------
        nb_elements : int, optional
            Number of elements for dictionary.
        variable_nb_elements : bool, optional
            Is use variable number of elements for dictionary.
        value_types : list[type] or tuple[type, ...] or None, optional
            Type of dictionary values.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        dict[Any, Any] or None
            Dictionary containing the requested value types. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pydict``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pyfloat(
        self,
        left_digits: int | None = ...,
        right_digits: int | None = ...,
        positive: bool | None = ...,
        min_value: float | int | None = ...,
        max_value: float | int | None = ...,
        *,
        prob: float = ...,
    ) -> float | None:
        """Generate a float within the requested digit and value limits.

        Parameters
        ----------
        left_digits : int or None, optional
            Maximum number of digits before the decimal separator.
        right_digits : int or None, optional
            Maximum number of digits after the decimal separator.
        positive : bool or None, optional
            Restrict the generated number to positive values when True.
        min_value : float or int or None, optional
            Lower numeric bound interpreted by the native provider.
        max_value : float or int or None, optional
            Upper numeric bound interpreted by the native provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        float or None
            Floating-point value within the requested limits. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pyfloat``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pyint(
        self,
        min_value: int = ...,
        max_value: int = ...,
        step: int = ...,
        *,
        prob: float = ...,
    ) -> int | None:
        """Generate an integer within the requested interval and step.

        Parameters
        ----------
        min_value : int, optional
            Lower numeric bound interpreted by the native provider.
        max_value : int, optional
            Upper numeric bound interpreted by the native provider.
        step : int, optional
            Distance between eligible integers within the requested interval.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Integer sampled from the requested range. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pyint``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pyiterable(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
        *,
        prob: float = ...,
    ) -> Iterable[Any] | None:
        """Generate an iterable with the selected constraints.

        Parameters
        ----------
        nb_elements : int, optional
            Requested number of elements before any size variation.
        variable_nb_elements : bool, optional
            Vary the number of elements around nb_elements.
        value_types : list[type] or tuple[type, ...] or None, optional
            Value types eligible for generated container contents.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Iterable[Any] or None
            Iterable populated with the selected element types. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pyiterable``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pylist(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
        *,
        prob: float = ...,
    ) -> list[Any] | None:
        """Generate a Python list with the selected constraints.

        Parameters
        ----------
        nb_elements : int, optional
            Requested number of elements before any size variation.
        variable_nb_elements : bool, optional
            Vary the number of elements around nb_elements.
        value_types : list[type] or tuple[type, ...] or None, optional
            Value types eligible for generated container contents.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[Any] or None
            List containing values of the selected types. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pylist``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pyobject(
        self,
        object_type: type[
            bool | str | float | int | tuple | set | list | Iterable | dict
        ]
        | None = ...,
        *,
        prob: float = ...,
    ) -> bool | str | float | int | tuple | set | list | Iterable | dict | None:
        """Generate a Python object of the selected type.

        Parameters
        ----------
        object_type : type or None, optional
            The type of the object to generate.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bool or str or float or int or tuple or set or list or Iterable or dict or None
            Value of the requested Python type. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pyobject``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pyset(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
        *,
        prob: float = ...,
    ) -> set[Any] | None:
        """Generate a Python set with the selected constraints.

        Parameters
        ----------
        nb_elements : int, optional
            Requested number of elements before any size variation.
        variable_nb_elements : bool, optional
            Vary the number of elements around nb_elements.
        value_types : list[type] or tuple[type, ...] or None, optional
            Value types eligible for generated container contents.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        set[Any] or None
            Set of distinct generated values. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pyset``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pystr(
        self,
        min_chars: int | None = ...,
        max_chars: int = ...,
        prefix: str = ...,
        suffix: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a string with the selected constraints.

        Parameters
        ----------
        min_chars : int or None, optional
            Minimum length of the random part.
        max_chars : int, optional
            Maximum length of the random part.
        prefix : str, optional
            An optional prefix to prepend to the random string.
        suffix : str, optional
            An optional suffix to append to the random string.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            String within the specified length limits. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pystr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pystrFormat(
        self,
        string_format: str = ...,
        letters: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Populate a string pattern with generated values.

        Parameters
        ----------
        string_format : str, optional
            Pattern containing placeholders for the generated string.
        letters : str, optional
            Character population used for alphabetic placeholders.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            String matching the supplied placeholder pattern. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pystr_format``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pystruct(
        self,
        count: int = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
        *,
        prob: float = ...,
    ) -> tuple[list, dict, dict] | None:
        """Build a nested collection of generated Python values.

        Parameters
        ----------
        count : int, optional
            Number of records to generate.
        value_types : list[type] or tuple[type, ...] or None, optional
            Value types eligible for generated container contents.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[list, dict, dict] or None
            A list and two dictionaries containing generated objects. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pystruct``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pytuple(
        self,
        nb_elements: int = ...,
        variable_nb_elements: bool = ...,
        value_types: list[type] | tuple[type, ...] | None = ...,
        allowed_types: list[type] | tuple[type, ...] | None = ...,
        *,
        prob: float = ...,
    ) -> tuple[Any, ...] | None:
        """Generate a tuple with the selected constraints.

        Parameters
        ----------
        nb_elements : int, optional
            Requested number of elements before any size variation.
        variable_nb_elements : bool, optional
            Vary the number of elements around nb_elements.
        value_types : list[type] or tuple[type, ...] or None, optional
            Value types eligible for generated container contents.
        allowed_types : list[type] or tuple[type, ...] or None, optional
            Additional value types accepted by the native provider.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[Any, ...] or None
            Tuple populated with the requested element types. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pytuple``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sbn9(self, separator: str = ..., *, prob: float = ...) -> str | None:
        """Generate a sbn9.

        Parameters
        ----------
        separator : str, optional
            Separator used to format the generated identifier.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Nine-character standard book number. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sbn9``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ein(self, *, prob: float = ...) -> str | None:
        """Generate a sample EIN.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Formatted employer identification number. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ein``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def invalidSsn(self, *, prob: float = ...) -> str | None:
        """Generate an invalid SSN.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A deliberately invalid social security number. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``invalid_ssn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def itin(self, *, prob: float = ...) -> str | None:
        """Generate a sample ITIN.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Individual taxpayer identification number. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``itin``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ssn(
        self,
        taxpayer_identification_number_type: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a sample SSN.

        Parameters
        ----------
        taxpayer_identification_number_type : str, optional
            Category of taxpayer identifier to generate.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Personal identification number formatted for the selected locale. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ssn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def androidPlatformToken(self, *, prob: float = ...) -> str | None:
        """Generate an Android platform token.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Android platform token for a user-agent header. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``android_platform_token``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def chrome(
        self,
        version_from: int = ...,
        version_to: int = ...,
        build_from: int = ...,
        build_to: int = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a Chrome user-agent string.

        Parameters
        ----------
        version_from : int, optional
            Lowest eligible browser version.
        version_to : int, optional
            Highest eligible browser version.
        build_from : int, optional
            Lowest eligible browser build.
        build_to : int, optional
            Highest eligible browser build.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            User-agent string for the selected browser family. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``chrome``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firefox(self, *, prob: float = ...) -> str | None:
        """Generate a Firefox user-agent string.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            User-agent string for the selected browser family. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``firefox``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def internetExplorer(self, *, prob: float = ...) -> str | None:
        """Generate an Internet Explorer user-agent string.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            User-agent string for the selected browser family. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``internet_explorer``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def iosPlatformToken(self, *, prob: float = ...) -> str | None:
        """Generate an iOS platform token.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            IOS platform token for a user-agent header. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ios_platform_token``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def linuxPlatformToken(self, *, prob: float = ...) -> str | None:
        """Generate a Linux platform token.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Linux platform token for a user-agent header. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``linux_platform_token``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def linuxProcessor(self, *, prob: float = ...) -> str | None:
        """Generate a Linux processor.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Processor description for a Linux user-agent string. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``linux_processor``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def macPlatformToken(self, *, prob: float = ...) -> str | None:
        """Build a macOS platform token for a user agent.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            MacOS platform token for a user-agent header. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``mac_platform_token``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def macProcessor(self, *, prob: float = ...) -> str | None:
        """Choose a macOS processor description.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Processor description for a macOS user-agent string. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``mac_processor``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def opera(self, *, prob: float = ...) -> str | None:
        """Generate an Opera user-agent string.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            User-agent string for the selected browser family. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``opera``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def safari(self, *, prob: float = ...) -> str | None:
        """Generate a Safari user-agent string.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            User-agent string for the selected browser family. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``safari``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def userAgent(self, *, prob: float = ...) -> str | None:
        """Build a browser user-agent string.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Browser identity string formatted for HTTP requests. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``user_agent``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def windowsPlatformToken(self, *, prob: float = ...) -> str | None:
        """Generate a Windows platform token.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Windows platform token for a user-agent header. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``windows_platform_token``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def basicPhoneNumber(self, *, prob: float = ...) -> str | None:
        """Generate a basic phone number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Basic phone number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``basic_phone_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def areaCode(self, *, prob: float = ...) -> str | None:
        """Generate an area code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Area code for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``area_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cellphoneNumber(self, *, prob: float = ...) -> str | None:
        """Generate a cellphone number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Cellphone number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cellphone_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cellphoneProviderCode(self, *, prob: float = ...) -> str | None:
        """Generate a cellphone provider code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Cellphone provider code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cellphone_provider_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def servicePhoneNumber(self, *, prob: float = ...) -> str | None:
        """Generate a service phone number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Service phone number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``service_phone_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def telephoneNumber(self, *, prob: float = ...) -> str | None:
        """Generate a telephone number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Telephone number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``telephone_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def telephoneProviderCode(self, *, prob: float = ...) -> str | None:
        """Generate a telephone provider code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Telephone provider code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``telephone_provider_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tollNumber(self, *, prob: float = ...) -> str | None:
        """Generate a toll number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Toll number for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``toll_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefix(self, *, prob: float = ...) -> str | None:
        """Generate a street prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def wilaya(self, *, prob: float = ...) -> str | None:
        """Generate a wilaya.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Wilaya for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``wilaya``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def catchPhraseAttribute(self, *, prob: float = ...) -> str | None:
        """Generate a catch phrase attribute.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Catch phrase attribute for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``catch_phrase_attribute``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def catchPhraseNoun(self, *, prob: float = ...) -> str | None:
        """Generate a catch phrase noun.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Catch phrase noun for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``catch_phrase_noun``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def catchPhraseVerb(self, *, prob: float = ...) -> str | None:
        """Generate a catch phrase verb.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Catch phrase verb for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``catch_phrase_verb``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mobileOperator(self, *, prob: float = ...) -> str | None:
        """Generate a mobile operator.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name of a local mobile phone operator. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``mobile_operator``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def initials(self, *, prob: float = ...) -> str | None:
        """Generate initials.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Initials for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``initials``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def operatorId(self, *, prob: float = ...) -> str | None:
        """Generate an operator ID.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Operator ID for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``operator_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def district(self, *, prob: float = ...) -> str | None:
        """Generate a district.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            District for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``district``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def providerCode(self, *, prob: float = ...) -> str | None:
        """Generate a provider code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Provider code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``provider_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateAr(self, *, prob: float = ...) -> str | None:
        """Generate a license plate in Arabic.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            License plate in Arabic for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_ar``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateEn(self, *, prob: float = ...) -> str | None:
        """Generate a license plate in English.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            License plate in English for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_en``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def districtSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a district suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            District suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``district_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def houseNumber(self, *, prob: float = ...) -> str | None:
        """Generate a house number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            House number for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``house_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def settlement(self, *, prob: float = ...) -> str | None:
        """Generate a settlement.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Settlement for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``settlement``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def settlementSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a settlement suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Settlement suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``settlement_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def street(self, *, prob: float = ...) -> str | None:
        """Generate a street.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def village(self, *, prob: float = ...) -> str | None:
        """Generate a village.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Village for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``village``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def villageSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a village suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Village suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``village_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def largeCompany(self, *, prob: float = ...) -> str | None:
        """Generate a large company.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Large company for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``large_company``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameUniqueToFemale(self, *, prob: float = ...) -> str | None:
        """Choose a family name specific to female records.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Female-specific family name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_unique_to_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameUniqueToMale(self, *, prob: float = ...) -> str | None:
        """Choose a family name specific to male records.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Male-specific family name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_unique_to_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameUnisex(self, *, prob: float = ...) -> str | None:
        """Generate a unisex family name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Unisex family name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_unisex``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def landlineNumber(self, *, prob: float = ...) -> str | None:
        """Generate a landline number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Landline number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def startDigit(self, *, prob: float = ...) -> str | None:
        """Generate a start digit.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Start digit for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``start_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vatId(self, *, prob: float = ...) -> str | None:
        """Generate a sample VAT ID.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Bulgarian VAT ID. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``vat_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def areaName(self, *, prob: float = ...) -> str | None:
        """Generate an area name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Area name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``area_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingName(self, *, prob: float = ...) -> str | None:
        """Generate a building name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Building name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``building_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def town(self, *, prob: float = ...) -> str | None:
        """Generate a town.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Town for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``town``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityName(self, *, prob: float = ...) -> str | None:
        """Generate a city name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``city_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vehicleCategoryLetter(self, *, prob: float = ...) -> str | None:
        """Generate a vehicle category letter.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Vehicle category letter for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``vehicle_category_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vehicleCategoryNumber(self, *, prob: float = ...) -> str | None:
        """Generate a vehicle category number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Vehicle category number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``vehicle_category_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vehicleSerialNumber(self, *, prob: float = ...) -> str | None:
        """Generate a vehicle serial number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Vehicle serial number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``vehicle_serial_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleCommon(self, *, prob: float = ...) -> str | None:
        """Generate a common female given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Common female given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_female_common``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleHinduism(self, *, prob: float = ...) -> str | None:
        """Generate a Hindu female given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Hindu female given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_female_hinduism``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleIslamic(self, *, prob: float = ...) -> str | None:
        """Generate an Islamic female given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Islamic female given name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_female_islamic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleCommon(self, *, prob: float = ...) -> str | None:
        """Generate a common male given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Common male given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_male_common``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleHinduism(self, *, prob: float = ...) -> str | None:
        """Generate a Hindu male given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Hindu male given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_male_hinduism``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleIslamic(self, *, prob: float = ...) -> str | None:
        """Generate an Islamic male given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Islamic male given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_male_islamic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameCommon(self, *, prob: float = ...) -> str | None:
        """Generate a common family name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Common family name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_common``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameFemaleIslamic(self, *, prob: float = ...) -> str | None:
        """Generate a female Islamic family name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Female Islamic family name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_female_islamic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameHinduism(self, *, prob: float = ...) -> str | None:
        """Generate a Hindu family name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Hindu family name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_hinduism``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameIslamic(self, *, prob: float = ...) -> str | None:
        """Generate an Islamic family name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Islamic family name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_islamic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityWithPostcode(self, *, prob: float = ...) -> str | None:
        """Generate a city with postal code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City with postal code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``city_with_postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetSuffixLong(self, *, prob: float = ...) -> str | None:
        """Generate a full street suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Full street suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_suffix_long``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetSuffixShort(self, *, prob: float = ...) -> str | None:
        """Generate a short street suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Short street suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_suffix_short``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def birthNumber(self, *, prob: float = ...) -> str | None:
        """Generate a birth number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Birth number for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``birth_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dkStreetName(self, *, prob: float = ...) -> str | None:
        """Generate a dk street name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Dk street name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``dk_street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localLatitude(self, *, prob: float = ...) -> Decimal | None:
        """Generate a latitude.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Decimal or None
            Latitude for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``local_latitude``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localLongitude(self, *, prob: float = ...) -> Decimal | None:
        """Generate a longitude.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Decimal or None
            Longitude for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``local_longitude``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def academicPrefix(self, *, prob: float = ...) -> str | None:
        """Generate an academic prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Academic prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``academic_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def academicSuffix(self, *, prob: float = ...) -> str | None:
        """Generate an academic suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Academic suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``academic_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dialingCode(self, *, prob: float = ...) -> str | None:
        """Generate a dialing code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Dialing code for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``dialing_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def canton(self, *, prob: float = ...) -> tuple[str, str] | None:
        """Select a Swiss canton and its abbreviation.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str] or None
            Swiss canton abbreviation and name. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``canton``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cantonCode(self, *, prob: float = ...) -> str | None:
        """Generate a canton code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Canton code for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``canton_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cantonName(self, *, prob: float = ...) -> str | None:
        """Generate a canton name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Canton name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``canton_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def landlineCode(self, *, prob: float = ...) -> str | None:
        """Generate a landline code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Landline code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``landline_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def civilStatus(self, *, prob: float = ...) -> tuple[str, str] | None:
        """Generate a civil status.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str] or None
            Civil status for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``civil_status``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def civilStatusCode(self, *, prob: float = ...) -> str | None:
        """Generate a civil status code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Civil status code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``civil_status_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def civilStatusName(self, *, prob: float = ...) -> str | None:
        """Generate a civil status name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Civil status name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``civil_status_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kvnr(self, *, prob: float = ...) -> str | None:
        """Generate a kvnr.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random health insurance number. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``kvnr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rvnr(
        self,
        birthdate: datetime.date | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a sample RVNR.

        Parameters
        ----------
        birthdate : date or None, optional
            Birth date encoded in the insurance number.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A valid German pension insurance number. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``rvnr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lineAddress(self, *, prob: float = ...) -> str | None:
        """Generate a line address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Line address for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``line_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def region(self, *, prob: float = ...) -> str | None:
        """Generate a region.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Region for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``region``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixLong(self, *, prob: float = ...) -> str | None:
        """Generate a full street prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Full street prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_prefix_long``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixShort(self, *, prob: float = ...) -> str | None:
        """Generate a short street prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Short street prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_prefix_short``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def policeId(self, *, prob: float = ...) -> str | None:
        """Generate a police ID.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Greek identity card number. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``police_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tin(self, *, prob: float = ...) -> str | None:
        """Generate a tin.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Greek personal TIN. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``tin``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalCodeLetter(self, *, prob: float = ...) -> str | None:
        """Generate a postal code letter.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code letter for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postal_code_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalcodeInProvince(
        self,
        province_abbr: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a postal code in a province.

        Parameters
        ----------
        province_abbr : str or None, optional
            Province abbreviation used to select a postal code.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code assigned to the requested province. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postalcode_in_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcodeInProvince(
        self,
        province_abbr: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a postal code in a province.

        Parameters
        ----------
        province_abbr : str or None, optional
            Province abbreviation used to select a postal code.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code assigned to the requested province. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postcode_in_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def province(self, *, prob: float = ...) -> str | None:
        """Generate a province.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Province for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provinceAbbr(self, *, prob: float = ...) -> str | None:
        """Generate a province abbreviation.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Province abbreviation for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``province_abbr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def county(self, *, prob: float = ...) -> str | None:
        """Generate a county.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            County for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``county``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pincodeInArmy(self, *, prob: float = ...) -> int | None:
        """Generate an army postal index number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Army postal index number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pincode_in_army``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pincodeInMilitary(self, *, prob: float = ...) -> int | None:
        """Generate a military postal index number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Military postal index number for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pincode_in_military``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pincodeInState(
        self,
        state_abbr: str | None = ...,
        include_union_territories: bool = ...,
        *,
        prob: float = ...,
    ) -> int | None:
        """Generate a postal index number within a state.

        Parameters
        ----------
        state_abbr : str or None, optional
            State Abbr, defaults to None.
        include_union_territories : bool, optional
            Include Union Territories ?, defaults to False.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Postal index number in the requested state. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pincode_in_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcodeInArmy(self, *, prob: float = ...) -> int | None:
        """Generate a postal code in army.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Postal code in army for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postcode_in_army``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcodeInMilitary(self, *, prob: float = ...) -> int | None:
        """Generate a postal code in military.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Postal code in military for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postcode_in_military``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def unionTerritory(self, *, prob: float = ...) -> str | None:
        """Generate a union territory.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Union territory for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``union_territory``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zipcodeInArmy(self, *, prob: float = ...) -> int | None:
        """Generate an army ZIP code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Army ZIP code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``zipcode_in_army``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def zipcodeInMilitary(self, *, prob: float = ...) -> int | None:
        """Generate a military ZIP code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Military ZIP code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``zipcode_in_military``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bharatSeriesLicensePlate(self, *, prob: float = ...) -> str | None:
        """Generate a Bharat Series vehicle plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Indian registration plate with a year and the BH marker.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``bharat_series_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def registrationNumber(self, *, prob: float = ...) -> str | None:
        """Generate an Indian vehicle registration number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Four-digit number from 0001 to 9999.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``registration_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rtoCode(self, *, prob: float = ...) -> str | None:
        """Generate an Indian transport district code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Two-digit regional transport office code.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``rto_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def seriesCode(self, *, prob: float = ...) -> str | None:
        """Generate a two-letter registration series.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Pair of letters for an Indian vehicle plate.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``series_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def singleSeriesCode(self, *, prob: float = ...) -> str | None:
        """Generate a one-letter registration series.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Single letter for an Indian vehicle plate.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``single_series_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def standardLicensePlate(self, *, prob: float = ...) -> str | None:
        """Generate a standard Indian license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            State, transport district, series and registration number.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``standard_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def stateCode(self, *, prob: float = ...) -> str | None:
        """Generate an Indian state or union territory code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Two-letter vehicle registration prefix.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``state_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def aadhaarId(self, *, prob: float = ...) -> str | None:
        """Generate an aadhaar ID.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Aadhaar ID for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``aadhaar_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def gstin(self, *, prob: float = ...) -> str | None:
        """Generate a sample GSTIN.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            GSTIN for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``gstin``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pan(self, *, prob: float = ...) -> str | None:
        """Generate a pan.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Pan for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pan``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingPrefix(self, *, prob: float = ...) -> str | None:
        """Generate a building prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Building prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``building_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityPrefixAbbr(self, *, prob: float = ...) -> str | None:
        """Generate a city prefix abbreviation.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City prefix abbreviation for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``city_prefix_abbr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityState(self, *, prob: float = ...) -> str | None:
        """Generate a city and state combination.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City and state combination for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``city_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rdNumber(self, *, prob: float = ...) -> str | None:
        """Generate a rd number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Rd number for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``rd_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def teReoEnding(self, *, prob: float = ...) -> str | None:
        """Generate te reo ending.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Te reo ending for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``te_reo_ending``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def teReoFirst(self, *, prob: float = ...) -> str | None:
        """Generate a te reo first.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Te reo first for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``te_reo_first``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def teReoPart(self, *, prob: float = ...) -> str | None:
        """Generate a te reo part.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Te reo part for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``te_reo_part``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingNameSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a building name suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Building name suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``building_name_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingUnitNumber(self, *, prob: float = ...) -> str | None:
        """Generate a building unit number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Building unit number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``building_unit_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def floorNumber(self, *, prob: float = ...) -> str | None:
        """Generate a floor number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Floor number for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``floor_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def floorUnitNumber(self, *, prob: float = ...) -> str | None:
        """Generate a floor unit number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Floor unit number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``floor_unit_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def luzonProvince(self, *, prob: float = ...) -> str | None:
        """Generate a luzon province.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Luzon province for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``luzon_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def luzonProvinceAddress(self, *, prob: float = ...) -> str | None:
        """Generate a luzon province address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Luzon province address for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``luzon_province_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def luzonProvincePostcode(self, *, prob: float = ...) -> str | None:
        """Generate a luzon province postal code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Luzon province postal code for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``luzon_province_postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def metroManilaAddress(self, *, prob: float = ...) -> str | None:
        """Generate a metro manila address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Metro manila address for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``metro_manila_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def metroManilaLgu(self, *, prob: float = ...) -> str | None:
        """Generate a metro manila lgu.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Metro manila lgu for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``metro_manila_lgu``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def metroManilaPostcode(self, *, prob: float = ...) -> str | None:
        """Generate a metro manila postal code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Metro manila postal code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``metro_manila_postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mindanaoProvince(self, *, prob: float = ...) -> str | None:
        """Generate a mindanao province.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Mindanao province for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``mindanao_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mindanaoProvinceAddress(self, *, prob: float = ...) -> str | None:
        """Generate a mindanao province address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Mindanao province address for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``mindanao_province_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mindanaoProvincePostcode(self, *, prob: float = ...) -> str | None:
        """Generate a mindanao province postal code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Mindanao province postal code for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``mindanao_province_postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ordinalFloorNumber(self, *, prob: float = ...) -> str | None:
        """Generate an ordinal floor number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Ordinal floor number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ordinal_floor_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ordinalStreetNumber(self, *, prob: float = ...) -> str | None:
        """Generate an ordinal street number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Ordinal street number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ordinal_street_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def partitionedBuildingNumber(self, *, prob: float = ...) -> str | None:
        """Generate a partitioned building number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Partitioned building number for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``partitioned_building_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provinceLgu(self, *, prob: float = ...) -> str | None:
        """Generate a province lgu.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Province lgu for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``province_lgu``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def standaloneBuildingNumber(self, *, prob: float = ...) -> str | None:
        """Generate a standalone building number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Standalone building number for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``standalone_building_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subdivisionBlockNumber(self, *, prob: float = ...) -> str | None:
        """Generate a subdivision block number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Subdivision block number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``subdivision_block_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subdivisionLotNumber(self, *, prob: float = ...) -> str | None:
        """Generate a subdivision lot number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Subdivision lot number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``subdivision_lot_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subdivisionName(self, *, prob: float = ...) -> str | None:
        """Generate a subdivision name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Subdivision name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``subdivision_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subdivisionNameSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a subdivision name suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Subdivision name suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``subdivision_name_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subdivisionUnitNumber(self, *, prob: float = ...) -> str | None:
        """Generate a subdivision unit number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Subdivision unit number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``subdivision_unit_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def visayasProvince(self, *, prob: float = ...) -> str | None:
        """Generate a visayas province.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Visayas province for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``visayas_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def visayasProvinceAddress(self, *, prob: float = ...) -> str | None:
        """Generate a visayas province address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Visayas province address for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``visayas_province_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def visayasProvincePostcode(self, *, prob: float = ...) -> str | None:
        """Generate a visayas province postal code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Visayas province postal code for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``visayas_province_postcode``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def automobileLicensePlate(self, *, prob: float = ...) -> str | None:
        """Generate an automobile license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Automobile license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``automobile_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def motorcycleLicensePlate(self, *, prob: float = ...) -> str | None:
        """Generate a motorcycle license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Motorcycle license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``motorcycle_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def protocolLicensePlate(self, *, prob: float = ...) -> str | None:
        """Generate a protocol license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Protocol license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``protocol_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyType(self, *, prob: float = ...) -> str | None:
        """Generate a company type.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company type for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_type``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomCompanyAcronym(self, *, prob: float = ...) -> str | None:
        """Generate a random company acronym.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Random company acronym for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_company_acronym``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomCompanyAdjective(self, *, prob: float = ...) -> str | None:
        """Generate a random company adjective.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Random company adjective for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_company_adjective``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomCompanyNounChain(self, *, prob: float = ...) -> str | None:
        """Generate a random company noun chain.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Random company noun chain for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_company_noun_chain``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomCompanyProduct(self, *, prob: float = ...) -> str | None:
        """Generate a random company product.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Random company product for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_company_product``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishParagraph(
        self,
        nb_sentences: int = ...,
        variable_nb_sentences: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate an English paragraph.

        Parameters
        ----------
        nb_sentences : int, optional
            Requested number of sentences before any size variation.
        variable_nb_sentences : bool, optional
            Vary the number of sentences around nb_sentences.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            English paragraph for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``english_paragraph``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishParagraphs(
        self,
        nb: int = ...,
        *,
        prob: float = ...,
    ) -> list[str] | None:
        """Generate English paragraphs.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            English paragraphs for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``english_paragraphs``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishSentence(
        self,
        nb_words: int = ...,
        variable_nb_words: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate an English sentence.

        Parameters
        ----------
        nb_words : int, optional
            Requested number of words before any size variation.
        variable_nb_words : bool, optional
            Vary the number of words around nb_words.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            English sentence for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``english_sentence``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishSentences(
        self,
        nb: int = ...,
        *,
        prob: float = ...,
    ) -> list[str] | None:
        """Generate English sentences.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            English sentences for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``english_sentences``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishText(
        self,
        max_nb_chars: int = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate an English text.

        Parameters
        ----------
        max_nb_chars : int, optional
            Maximum length of the generated text, including whitespace.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            English text for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``english_text``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishTexts(
        self,
        nb_texts: int = ...,
        max_nb_chars: int = ...,
        *,
        prob: float = ...,
    ) -> list[str] | None:
        """Generate English passages.

        Parameters
        ----------
        nb_texts : int, optional
            Number of text blocks to generate.
        max_nb_chars : int, optional
            Maximum length of the generated text, including whitespace.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            English passages for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``english_texts``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishWord(self, *, prob: float = ...) -> str | None:
        """Generate an English word.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            English word for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``english_word``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishWords(
        self,
        nb: int = ...,
        unique: bool = ...,
        *,
        prob: float = ...,
    ) -> list[str] | None:
        """Generate English words.

        Parameters
        ----------
        nb : int, optional
            Number of generated items.
        unique : bool, optional
            Require distinct elements within the generated sample.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            English words for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``english_words``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def gemstoneName(self, *, prob: float = ...) -> str | None:
        """Generate a gemstone name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Gemstone name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``gemstone_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mountainName(self, *, prob: float = ...) -> str | None:
        """Generate a mountain name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Mountain name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``mountain_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plantName(self, *, prob: float = ...) -> str | None:
        """Generate a plant name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Plant name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``plant_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomObjectName(self, *, prob: float = ...) -> str | None:
        """Generate a random object name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Random object name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_object_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def spaceObjectName(self, *, prob: float = ...) -> str | None:
        """Generate a space object name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Space object name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``space_object_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def area2LandlineNumber(self, *, prob: float = ...) -> str | None:
        """Generate an area2 landline number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Area2 landline number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bayantelArea2LandlineNumber(self, *, prob: float = ...) -> str | None:
        """Generate a bayantel area2 landline number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Bayantel area2 landline number for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``bayantel_area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bayantelLandlineIdentifier(self, *, prob: float = ...) -> str | None:
        """Generate a bayantel landline identifier.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Bayantel landline identifier for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``bayantel_landline_identifier``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def globeArea2LandlineNumber(self, *, prob: float = ...) -> str | None:
        """Generate a globe area2 landline number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Globe area2 landline number for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``globe_area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def globeMobileNumber(self, *, prob: float = ...) -> str | None:
        """Generate a globe mobile number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Globe mobile number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``globe_mobile_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def globeMobileNumberPrefix(self, *, prob: float = ...) -> str | None:
        """Generate a globe mobile number prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Globe mobile number prefix for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``globe_mobile_number_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def miscArea2LandlineNumber(self, *, prob: float = ...) -> str | None:
        """Generate a misc area2 landline number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Misc area2 landline number for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``misc_area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def miscLandlineIdentifier(self, *, prob: float = ...) -> str | None:
        """Generate a misc landline identifier.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Misc landline identifier for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``misc_landline_identifier``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def mobileNumber(self, *, prob: float = ...) -> str | None:
        """Generate a mobile number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Mobile number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``mobile_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nonArea2LandlineAreaCode(self, *, prob: float = ...) -> str | None:
        """Generate a non area2 landline area code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Non area2 landline area code for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``non_area2_landline_area_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nonArea2LandlineNumber(self, *, prob: float = ...) -> str | None:
        """Generate a non area2 landline number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Non area2 landline number for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``non_area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pldtArea2LandlineNumber(self, *, prob: float = ...) -> str | None:
        """Generate a pldt area2 landline number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Pldt area2 landline number for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pldt_area2_landline_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def smartMobileNumber(self, *, prob: float = ...) -> str | None:
        """Generate a smart mobile number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Smart mobile number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``smart_mobile_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def smartMobileNumberPrefix(self, *, prob: float = ...) -> str | None:
        """Generate a smart mobile number prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Smart mobile number prefix for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``smart_mobile_number_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sunMobileNumber(self, *, prob: float = ...) -> str | None:
        """Generate a sun mobile number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Sun mobile number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sun_mobile_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sunMobileNumberPrefix(self, *, prob: float = ...) -> str | None:
        """Generate a sun mobile number prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Sun mobile number prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sun_mobile_number_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def gsis(self, *, prob: float = ...) -> str | None:
        """Generate gsis.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Gsis for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``gsis``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pagibig(self, *, prob: float = ...) -> str | None:
        """Generate a pagibig.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Pagibig for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pagibig``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def philhealth(self, *, prob: float = ...) -> str | None:
        """Generate a philhealth.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Philhealth for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``philhealth``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sss(self, *, prob: float = ...) -> str | None:
        """Generate a sss.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Sss for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sss``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def umid(self, *, prob: float = ...) -> str | None:
        """Generate an umid.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Umid for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``umid``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def municipality(self, *, prob: float = ...) -> str | None:
        """Generate a municipality.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Municipality for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``municipality``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def municipalityCode(self, *, prob: float = ...) -> str | None:
        """Generate a municipality code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Municipality code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``municipality_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provincesCode(self, *, prob: float = ...) -> str | None:
        """Generate a provinces code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Provinces code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``provinces_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetMunicipality(self, *, prob: float = ...) -> str | None:
        """Generate a street municipality.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street municipality for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_municipality``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetProcer(self, *, prob: float = ...) -> str | None:
        """Generate a street procer.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street procer for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_procer``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetProvince(self, *, prob: float = ...) -> str | None:
        """Generate a street province.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street province for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateMercosur(self, *, prob: float = ...) -> str | None:
        """Generate a sample MERCOSUR license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            MERCOSUR license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_mercosur``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateOld(self, *, prob: float = ...) -> str | None:
        """Generate a legacy license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Legacy license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_old``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyCuit(self, *, prob: float = ...) -> str | None:
        """Generate an Argentine company tax identifier.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            CUIT formatted for a company.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_cuit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cuil(self, *, prob: float = ...) -> str | None:
        """Generate an Argentine personal labor identifier.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            CUIL formatted for an individual.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cuil``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cuit(self, *, prob: float = ...) -> str | None:
        """Generate an Argentine tax identifier.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            CUIT for an individual or company.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cuit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dni(self, *, prob: float = ...) -> str | None:
        """Generate an Argentine national identity number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            DNI digits for an individual.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``dni``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cif(self, *, prob: float = ...) -> str | None:
        """Generate a cif.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Spanish CIF. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cif``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nie(self, *, prob: float = ...) -> str | None:
        """Generate a nie.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Spanish NIE. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``nie``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nif(self, *, prob: float = ...) -> str | None:
        """Generate a sample NIF.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Tax identifier formatted for the selected locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``nif``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nuss(self, company: bool = ..., *, prob: float = ...) -> str | None:
        """Generate a nuss.

        Parameters
        ----------
        company : bool, optional
            Flag to indicate if we should generate a company NUSS.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Spanish Social Security Number (Número de la Seguridad Social).
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``nuss``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def commonStreetName(self, *, prob: float = ...) -> str | None:
        """Generate a common street name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Common street name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``common_street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def commune(self, *, prob: float = ...) -> str | None:
        """Generate a commune.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Commune for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``commune``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def communeAndRegion(self, *, prob: float = ...) -> str | None:
        """Generate a commune and region.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Commune and region for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``commune_and_region``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def communeCode(self, *, prob: float = ...) -> str | None:
        """Generate a commune code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Commune code for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``commune_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def highwayName(self, *, prob: float = ...) -> str | None:
        """Generate a highway name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Highway name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``highway_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def historicPeopleStreetName(self, *, prob: float = ...) -> str | None:
        """Generate a historic people street name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Historic people street name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``historic_people_street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plantStreetName(self, *, prob: float = ...) -> str | None:
        """Generate a plant street name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Plant street name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``plant_street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provinceCode(self, *, prob: float = ...) -> str | None:
        """Generate a province code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Province code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``province_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def regionCode(self, *, prob: float = ...) -> str | None:
        """Generate a region code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Region code for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``region_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def roadName(self, *, prob: float = ...) -> str | None:
        """Generate a road name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Road name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``road_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateDiplomatic(self, *, prob: float = ...) -> str | None:
        """Generate a diplomatic license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Diplomatic license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_diplomatic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateNew(self, *, prob: float = ...) -> str | None:
        """Generate a new-style license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            New-style license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_new``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlatePolice(self, *, prob: float = ...) -> str | None:
        """Generate a police license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Police license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_police``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateTemporary(self, *, prob: float = ...) -> str | None:
        """Generate a temporary license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Temporary license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_temporary``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyPrefix(self, *, prob: float = ...) -> str | None:
        """Generate a company prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def givenName(self, *, prob: float = ...) -> str | None:
        """Generate a given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Given name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``given_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def givenNameFemale(self, *, prob: float = ...) -> str | None:
        """Generate a female given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Female given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``given_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def givenNameMale(self, *, prob: float = ...) -> str | None:
        """Generate a male given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Male given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``given_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cellphoneBlock(self, *, prob: float = ...) -> str | None:
        """Generate a cellphone block.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Cellphone block for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cellphone_block``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def specialCode(self, *, prob: float = ...) -> str | None:
        """Generate a special code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Special code for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``special_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyRut(self, *, prob: float = ...) -> str | None:
        """Generate a company rut.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Chilean RUT between 60.000.000 and 99.999.999. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_rut``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def personRut(self, *, prob: float = ...) -> str | None:
        """Generate a person rut.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Chilean RUT between a 10 and 31.999.999 range. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``person_rut``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rut(
        self,
        min: int = ...,
        max: int = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a rut.

        Parameters
        ----------
        min : int, optional
            Minimum RUT to generate.
        max : int, optional
            Maximum RUT to generate.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Chilean RUT between 35.000.000 and 99.999.999. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``rut``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def department(self, *, prob: float = ...) -> str | None:
        """Generate a department.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Department for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``department``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def departmentCode(self, *, prob: float = ...) -> str | None:
        """Generate a department code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Department code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``department_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def legalPersonNit(self, *, prob: float = ...) -> str | None:
        """Generate a legal person NIT.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Legal person NIT for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``legal_person_nit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def legalPersonNitWithCheckDigit(self, *, prob: float = ...) -> str | None:
        """Generate a legal person NIT with check digit.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Legal person NIT with check digit for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``legal_person_nit_with_check_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def naturalPersonNit(self, *, prob: float = ...) -> str | None:
        """Generate a natural person NIT.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Natural person NIT for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``natural_person_nit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def naturalPersonNitWithCheckDigit(self, *, prob: float = ...) -> str | None:
        """Generate a natural person NIT with check digit.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Natural person NIT with check digit for the configured locale. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``natural_person_nit_with_check_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nuip(self, *, prob: float = ...) -> str | None:
        """Generate a sample NUIP.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            NUIP for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``nuip``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def autonomousCommunity(self, *, prob: float = ...) -> str | None:
        """Generate an autonomous community.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Autonomous community for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``autonomous_community``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def stateName(self, *, prob: float = ...) -> str | None:
        """Generate a state name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            State name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``state_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateByProvince(
        self,
        province_prefix: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a license plate by province.

        Parameters
        ----------
        province_prefix : str or None, optional
            Province prefix used on the license plate.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Registration plate for the requested province. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_by_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateUnified(self, *, prob: float = ...) -> str | None:
        """Generate a unified license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Unified license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_unified``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomNameComplements(self, *, prob: float = ...) -> str | None:
        """Generate random name complements.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Random name complements for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_name_complements``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityAdjective(self, *, prob: float = ...) -> str | None:
        """Generate a city adjective.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City adjective for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``city_adjective``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateByState(
        self,
        state_abbr: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a license plate by state.

        Parameters
        ----------
        state_abbr : str or None, optional
            State abbreviation used to select localized address data.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Registration plate for the requested state. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_by_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateCdmx(self, *, prob: float = ...) -> str | None:
        """Generate a license plate CDMX.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            License plate CDMX for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_cdmx``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateState(self, *, prob: float = ...) -> str | None:
        """Generate a license plate state.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            License plate state for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_state``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateStateAbbr(self, *, prob: float = ...) -> str | None:
        """Generate a license plate state abbreviation.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            License plate state abbreviation for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_state_abbr``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def motorcycleLicensePlateCdmx(self, *, prob: float = ...) -> str | None:
        """Generate a motorcycle license plate CDMX.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Motorcycle license plate CDMX for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``motorcycle_license_plate_cdmx``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def motorcycleLicensePlateNational(self, *, prob: float = ...) -> str | None:
        """Generate a motorcycle license plate national.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Motorcycle license plate national for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``motorcycle_license_plate_national``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def publicTransportLicensePlate(self, *, prob: float = ...) -> str | None:
        """Generate a public transport license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Public transport license plate for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``public_transport_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def publicTransportLicensePlateLettered(
        self,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a lettered public transit license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Lettered public transit license plate for the configured locale. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``public_transport_license_plate_lettered``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def publicTransportLicensePlateNumbered(
        self,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a numbered public transit license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Numbered public transit license plate for the configured locale. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``public_transport_license_plate_numbered``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def clabe(
        self,
        bank_code: int | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a sample CLABE.

        Parameters
        ----------
        bank_code : int or None, optional
            Bank identifier to include in the CLABE.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A fake CLABE number. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``clabe``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def curp(self, *, prob: float = ...) -> str | None:
        """Generate a sample CURP.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Mexican CURP (Unique Population Registry Code). Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``curp``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def electorCode(
        self,
        gender: Literal["H", "M"] | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate an elector code.

        Parameters
        ----------
        gender : Literal['H', 'M'] or None, optional
            Gender for which to generate the code. Will be randomly selected if not
            provided.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random INE elector code. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``elector_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rfc(self, natural: bool = ..., *, prob: float = ...) -> str | None:
        """Generate a sample RFC.

        Parameters
        ----------
        natural : bool, optional
            Whether to return the RFC of a natural person. Otherwise return the RFC
            of a legal person.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random Mexican RFC. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``rfc``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cedula(self, cedula_type: str | None = ..., *, prob: float = ...) -> str | None:
        """Generate a Venezuelan identity card number.

        Parameters
        ----------
        cedula_type : str or None, optional
            V or E, or None to let the provider choose.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Identity card number with its type prefix.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cedula``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rif(self, rif_type: str | None = ..., *, prob: float = ...) -> str | None:
        """Generate a Venezuelan tax registration number.

        Parameters
        ----------
        rif_type : str or None, optional
            V, E, J, P or G, or None to let the provider choose.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            RIF with its type prefix and check digit.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``rif``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameEst(self, *, prob: float = ...) -> str | None:
        """Generate an Estonian given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Estonian given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_est``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleEst(self, *, prob: float = ...) -> str | None:
        """Generate an Estonian female given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Estonian female given name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_female_est``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleRus(self, *, prob: float = ...) -> str | None:
        """Generate a Russian female given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Russian female given name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_female_rus``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleEst(self, *, prob: float = ...) -> str | None:
        """Generate an Estonian male given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Estonian male given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_male_est``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleRus(self, *, prob: float = ...) -> str | None:
        """Generate a Russian male given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Russian male given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_male_rus``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameRus(self, *, prob: float = ...) -> str | None:
        """Generate a Russian given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Russian given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_rus``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameEst(self, *, prob: float = ...) -> str | None:
        """Generate an Estonian family name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Estonian family name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_est``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNameRus(self, *, prob: float = ...) -> str | None:
        """Generate a Russian family name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Russian family name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_rus``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyBusinessId(self, *, prob: float = ...) -> str | None:
        """Generate a company business ID.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company business ID for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_business_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyVat(self, *, prob: float = ...) -> str | None:
        """Generate a company VAT.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company VAT for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_vat``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def englishCatchPhrase(self, *, prob: float = ...) -> str | None:
        """Generate an English catch phrase.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            English catch phrase for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``english_catch_phrase``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomGoodServiceAdjective(self, *, prob: float = ...) -> str | None:
        """Generate a random good service adjective.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Random good service adjective for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_good_service_adjective``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomGoodServiceAdjectiveChain(self, *, prob: float = ...) -> str | None:
        """Generate a random good service adjective chain.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Random good service adjective chain for the configured locale. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_good_service_adjective_chain``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomNounIshGoodTrait(self, *, prob: float = ...) -> str | None:
        """Generate a noun describing a positive trait.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Noun describing a positive trait for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_noun_ish_good_trait``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def randomObjectOfConcern(self, *, prob: float = ...) -> str | None:
        """Generate a subject of concern.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Subject of concern for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``random_object_of_concern``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def apeCode(
        self,
        version: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate an ape code.

        Parameters
        ----------
        version : str or None, optional
            Set to ``"naf-2003"`` to return a valid NAF 2003 APE code.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Ape code for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ape_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ide(self, *, prob: float = ...) -> str | None:
        """Generate an ide.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Ide for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ide``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def idi(self, *, prob: float = ...) -> str | None:
        """Generate an idi.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Idi for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``idi``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rcsNumber(
        self,
        city: str = ...,
        letter: str = ...,
        siren: str = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a sample RCS number.

        Parameters
        ----------
        city : str, optional
            Force city name.
        letter : str, optional
            Force letter.
        siren : str, optional
            Force SIREN.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            RCS number for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``rcs_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def siren(self, *, prob: float = ...) -> str | None:
        """Generate a sample SIREN.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            SIREN for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``siren``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def siret(
        self,
        max_sequential_digits: int = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a sample SIRET.

        Parameters
        ----------
        max_sequential_digits : int, optional
            Maximum run of sequential digits allowed in the SIRET.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            SIRET for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``siret``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def uid(self, *, prob: float = ...) -> str | None:
        """Generate a sample UID.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            UID for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``uid``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def departmentName(self, *, prob: float = ...) -> str | None:
        """Generate a department name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Department name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``department_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def departmentNumber(self, *, prob: float = ...) -> str | None:
        """Generate a department number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Department number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``department_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def areaCodeWithSeparator(self, *, prob: float = ...) -> str | None:
        """Generate an area code with separator.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Area code with separator for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``area_code_with_separator``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def areaCodeWithoutSeparator(self, *, prob: float = ...) -> str | None:
        """Generate an area code without separator.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Area code without separator for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``area_code_without_separator``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def dayOfWeekInGuj(self, *, prob: float = ...) -> str | None:
        """Generate a day of week in Gujarati.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Day of week in Gujarati for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``day_of_week_in_guj``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def monthInGuj(self, *, prob: float = ...) -> str | None:
        """Generate a month in Gujarati.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Month in Gujarati for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``month_in_guj``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def monthNameInGuj(self, *, prob: float = ...) -> str | None:
        """Generate a month name in Gujarati.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Month name in Gujarati for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``month_name_in_guj``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetTitle(self, *, prob: float = ...) -> str | None:
        """Generate a street title.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street title for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_title``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityPart(self, *, prob: float = ...) -> str | None:
        """Generate a city part.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City part for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``city_part``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def frequentStreetName(self, *, prob: float = ...) -> str | None:
        """Generate a frequent street name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Frequent street name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``frequent_street_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def realCityName(self, *, prob: float = ...) -> str | None:
        """Generate a city name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``real_city_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetAddressWithCounty(self, *, prob: float = ...) -> str | None:
        """Generate a street address with county.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street address with county for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_address_with_county``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemaleAbbreviated(self, *, prob: float = ...) -> str | None:
        """Generate an abbreviated female given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Abbreviated female given name for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_female_abbreviated``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMaleAbbreviated(self, *, prob: float = ...) -> str | None:
        """Generate an abbreviated male given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Abbreviated male given name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_male_abbreviated``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def villagePrefix(self, *, prob: float = ...) -> str | None:
        """Generate a village prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Village prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``village_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def middleName(self, *, prob: float = ...) -> str | None:
        """Generate a middle name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Middle name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``middle_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postcodeCityProvince(self, *, prob: float = ...) -> str | None:
        """Generate a postal code city province.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code city province for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postcode_city_province``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cie(self, *, prob: float = ...) -> str | None:
        """Generate a sample CIE.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            CIE for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cie``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def isLeapYear(self, year: int, *, prob: float = ...) -> bool | None:
        """Return whether the supplied year is a leap year.

        Parameters
        ----------
        year : int
            Calendar year to check.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        bool or None
            True if the supplied year contains a leap day. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``is_leap_year``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def ban(self, *, prob: float = ...) -> str | None:
        """Generate a ban.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Ban for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``ban``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def chome(self, *, prob: float = ...) -> str | None:
        """Generate a chome.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Chome for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``chome``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def gou(self, *, prob: float = ...) -> str | None:
        """Generate a gou.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Gou for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``gou``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def prefecture(self, *, prob: float = ...) -> str | None:
        """Generate a prefecture.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Prefecture for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``prefecture``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def classificationNumber(self, *, prob: float = ...) -> str | None:
        """Generate a classification number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Classification number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``classification_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kana(self, *, prob: float = ...) -> str | None:
        """Generate a kana.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Kana for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``kana``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def serialNumber(self, *, prob: float = ...) -> str | None:
        """Generate a serial number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Serial number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``serial_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jan(self, length: int = ..., *, prob: float = ...) -> str | None:
        """Generate a JAN barcode.

        Parameters
        ----------
        length : int, optional
            Number of digits in the JAN barcode.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A JAN barcode including its check digit. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``jan``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jan13(self, *, prob: float = ...) -> str | None:
        """Generate a JAN-13 barcode.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A 13-digit JAN barcode including its check digit. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``jan13``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def jan8(self, *, prob: float = ...) -> str | None:
        """Generate a JAN-8 barcode.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A 8-digit JAN barcode including its check digit. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``jan8``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyCategory(self, *, prob: float = ...) -> str | None:
        """Generate a company category.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company category for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_category``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def traditionalMonthName(self, *, prob: float = ...) -> str | None:
        """Generate a traditional month name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Traditional month name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``traditional_month_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstKanaName(self, *, prob: float = ...) -> str | None:
        """Generate a first kana name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            First kana name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_kana_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstKanaNameFemale(self, *, prob: float = ...) -> str | None:
        """Generate a female first kana name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Female first kana name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_kana_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstKanaNameMale(self, *, prob: float = ...) -> str | None:
        """Generate a male first kana name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Male first kana name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_kana_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameFemalePair(
        self,
        *,
        prob: float = ...,
    ) -> tuple[str, str, str] | None:
        """Generate set of equivalent female given names.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str, str] or None
            Set of equivalent female given names for the configured locale. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_female_pair``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameMalePair(
        self,
        *,
        prob: float = ...,
    ) -> tuple[str, str, str] | None:
        """Generate set of equivalent male given names.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str, str] or None
            Set of equivalent male given names for the configured locale. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_male_pair``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNamePair(self, *, prob: float = ...) -> tuple[str, str, str] | None:
        """Generate a given name in three writing systems.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str, str] or None
            Given name with matching kana and romanized spellings. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_pair``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstRomanizedName(self, *, prob: float = ...) -> str | None:
        """Generate a first romanized name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            First romanized name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_romanized_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstRomanizedNameFemale(self, *, prob: float = ...) -> str | None:
        """Generate a female first romanized name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Female first romanized name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_romanized_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstRomanizedNameMale(self, *, prob: float = ...) -> str | None:
        """Generate a male first romanized name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Male first romanized name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_romanized_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kanaName(self, *, prob: float = ...) -> str | None:
        """Generate a kana name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Kana name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``kana_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kanaNameFemale(self, *, prob: float = ...) -> str | None:
        """Generate a female kana name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Female kana name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``kana_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kanaNameMale(self, *, prob: float = ...) -> str | None:
        """Generate a male kana name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Male kana name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``kana_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastKanaName(self, *, prob: float = ...) -> str | None:
        """Generate a last kana name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Last kana name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_kana_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastNamePair(self, *, prob: float = ...) -> tuple[str, str, str] | None:
        """Generate a family name in three writing systems.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str, str] or None
            Family name with matching kana and romanized spellings. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_name_pair``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def lastRomanizedName(self, *, prob: float = ...) -> str | None:
        """Generate a last romanized name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Last romanized name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``last_romanized_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def romanizedName(self, *, prob: float = ...) -> str | None:
        """Generate a romanized name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Romanized name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``romanized_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def romanizedNameFemale(self, *, prob: float = ...) -> str | None:
        """Generate a female romanized name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Female romanized name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``romanized_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def romanizedNameMale(self, *, prob: float = ...) -> str | None:
        """Generate a male romanized name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Male romanized name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``romanized_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def addressDetail(self, *, prob: float = ...) -> str | None:
        """Generate an address detail.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Address detail for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``address_detail``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def borough(self, *, prob: float = ...) -> str | None:
        """Generate a borough.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Borough for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``borough``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingDong(self, *, prob: float = ...) -> str | None:
        """Generate a building dong.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Building dong for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``building_dong``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingNumberSegregated(self, *, prob: float = ...) -> str | None:
        """Generate a separate building number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random building number distinguished with sub-building-number(가지 번호).
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``building_number_segregated``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingNumberUnderground(self, *, prob: float = ...) -> str | None:
        """Generate an underground building number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            A random building number with undergrond entrances. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``building_number_underground``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def buildingSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a building suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Building suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``building_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def landAddress(self, *, prob: float = ...) -> str | None:
        """Generate a land address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Land address for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``land_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def landNumber(self, *, prob: float = ...) -> str | None:
        """Generate a land number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Land number for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``land_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def metropolitanCity(self, *, prob: float = ...) -> str | None:
        """Generate a metropolitan city.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Metropolitan city for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``metropolitan_city``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def oldPostalCode(self, *, prob: float = ...) -> str | None:
        """Generate an old postal code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Old postal code for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``old_postal_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def postalCode(  # NOSONAR(S1845) - Distinct Faker formatter names.
        self,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a postal code.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Postal code for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``postal_code``.
        Keep this formatter distinct from Faker's ``postalcode`` formatter.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def road(self, *, prob: float = ...) -> str | None:
        """Generate a road.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Road for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``road``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def roadAddress(self, *, prob: float = ...) -> str | None:
        """Generate a road address.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Road address for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``road_address``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def roadNumber(self, *, prob: float = ...) -> str | None:
        """Generate a road number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Road number for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``road_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def roadSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a road suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Road suffix for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``road_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def townSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a town suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Town suffix for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``town_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def brandSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a brand suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Brand suffix for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``brand_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyNameWord(self, *, prob: float = ...) -> str | None:
        """Generate a company name word.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company name word for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_name_word``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateCar(self, *, prob: float = ...) -> str | None:
        """Generate a car license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Car license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_car``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateMotorbike(self, *, prob: float = ...) -> str | None:
        """Generate a motorcycle license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Motorcycle license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_motorbike``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def firstNameUnisex(self, *, prob: float = ...) -> str | None:
        """Generate a unisex given name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Unisex given name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``first_name_unisex``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetNameAdjectiveFeminine(self, *, prob: float = ...) -> str | None:
        """Generate a feminine street name adjective.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Feminine street name adjective for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_name_adjective_feminine``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetNameUniversal(self, *, prob: float = ...) -> str | None:
        """Generate a gender-neutral street name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Gender-neutral street name for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_name_universal``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixFeminine(self, *, prob: float = ...) -> str | None:
        """Generate a feminine street prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Feminine street prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_prefix_feminine``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixFeminineShort(self, *, prob: float = ...) -> str | None:
        """Generate a short feminine street prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Short feminine street prefix for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_prefix_feminine_short``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixMasculine(self, *, prob: float = ...) -> str | None:
        """Generate a masculine street prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Masculine street prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_prefix_masculine``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetPrefixMasculineShort(self, *, prob: float = ...) -> str | None:
        """Generate a short masculine street prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Short masculine street prefix for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_prefix_masculine_short``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def licensePlateRegexFormats(self, *, prob: float = ...) -> list[str] | None:
        """List the patterns used for license plates.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        list[str] or None
            Regular expressions describing the supported license plate formats.
            Return None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``license_plate_regex_formats``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def localRegon(self, *, prob: float = ...) -> str | None:
        """Generate a local REGON.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Local REGON for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``local_regon``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def regon(self, *, prob: float = ...) -> str | None:
        """Generate a sample REGON.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            REGON for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``regon``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def identityCardNumber(self, *, prob: float = ...) -> str | None:
        """Generate an identity card number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Identity card number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``identity_card_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nip(self, *, prob: float = ...) -> str | None:
        """Generate a sample NIP.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            NIP for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``nip``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pesel(
        self,
        date_of_birth: datetime.datetime | None = ...,
        sex: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a sample PESEL.

        Parameters
        ----------
        date_of_birth : datetime or None, optional
            Date of birth to encode in the PESEL.
        sex : str or None, optional
            Sex category used when generating the record.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            PESEL for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pesel``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def peselComputeCheckDigit(
        self,
        pesel: str,
        *,
        prob: float = ...,
    ) -> int | None:
        """Calculate the check digit of a PESEL identifier.

        Parameters
        ----------
        pesel : str
            PESEL digits to use in the checksum calculation.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Check digit calculated from the PESEL digits. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pesel_compute_check_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pwzDoctor(self, *, prob: float = ...) -> str | None:
        """Generate a sample PWZ medical registration number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            PWZ medical registration number for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pwz_doctor``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pwzDoctorComputeCheckDigit(
        self,
        x: Sequence[int],
        *,
        prob: float = ...,
    ) -> int | None:
        """Calculate the check digit of a doctor identifier.

        Parameters
        ----------
        x : Sequence[int]
            Registration digits used to calculate the check digit.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Check digit calculated from the medical registration digits. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pwz_doctor_compute_check_digit``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def pwzNurse(self, kind: str = ..., *, prob: float = ...) -> str | None:
        """Generate a sample PWZ nursing registration number.

        Parameters
        ----------
        kind : str, optional
            Nursing registration category.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            PWZ nursing registration number for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``pwz_nurse``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bairro(self, *, prob: float = ...) -> str | None:
        """Generate a bairro.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Bairro for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``bairro``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def estado(self, *, prob: float = ...) -> tuple[str, str] | None:
        """Generate a Brazilian state and abbreviation.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str] or None
            Brazilian state name and abbreviation. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``estado``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def estadoNome(self, *, prob: float = ...) -> str | None:
        """Generate a Brazilian state name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Brazilian state name. Return None when the probability check skips
            generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``estado_nome``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def estadoSigla(self, *, prob: float = ...) -> str | None:
        """Generate a Brazilian state abbreviation.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Abbreviation of a Brazilian state. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``estado_sigla``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def neighborhood(self, *, prob: float = ...) -> str | None:
        """Generate a neighborhood.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Neighborhood for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``neighborhood``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cnpj(
        self,
        use_alphanumeric: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a sample CNPJ.

        Parameters
        ----------
        use_alphanumeric : bool, optional
            Permit letters alongside digits in the company identifier.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            CNPJ for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cnpj``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyId(
        self,
        use_alphanumeric: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a company ID.

        Parameters
        ----------
        use_alphanumeric : bool, optional
            Permit letters alongside digits in the company identifier.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company ID for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cin(self, *, prob: float = ...) -> str | None:
        """Generate a cin.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Cin for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cin``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cpf(self, *, prob: float = ...) -> str | None:
        """Generate a sample CPF.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            CPF for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``cpf``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def rg(self, *, prob: float = ...) -> str | None:
        """Generate a sample RG.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            RG for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``rg``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def concelho(self, *, prob: float = ...) -> str | None:
        """Generate a concelho.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Concelho for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``concelho``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def distrito(self, *, prob: float = ...) -> str | None:
        """Generate a distrito.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Distrito for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``distrito``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def freguesia(self, *, prob: float = ...) -> str | None:
        """Generate a freguesia.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Freguesia for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``freguesia``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def placeName(self, *, prob: float = ...) -> str | None:
        """Generate a place name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Place name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``place_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nationality(self, *, prob: float = ...) -> str | None:
        """Generate a nationality.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Nationality for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``nationality``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateLetter(self, *, prob: float = ...) -> str | None:
        """Generate a plate letter.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Plate letter for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``plate_letter``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateNumber(self, *, prob: float = ...) -> str | None:
        """Generate a plate number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Plate number for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``plate_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateNumberExtra(self, *, prob: float = ...) -> str | None:
        """Generate an extra license plate number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Extra license plate number for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``plate_number_extra``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateNumberSpecial(self, *, prob: float = ...) -> str | None:
        """Generate a special license plate number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Special license plate number for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``plate_number_special``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a plate suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Plate suffix for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``plate_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def vehicleCategory(self, *, prob: float = ...) -> str | None:
        """Generate a vehicle category.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Vehicle category for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``vehicle_category``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def bic(self, *, prob: float = ...) -> str | None:
        """Generate a sample BIC.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            BIC for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``bic``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def checkingAccount(self, *, prob: float = ...) -> str | None:
        """Generate a checking account.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Checking account for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``checking_account``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def correspondentAccount(self, *, prob: float = ...) -> str | None:
        """Generate a correspondent account.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Correspondent account for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``correspondent_account``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def businessesInn(self, *, prob: float = ...) -> str | None:
        """Generate a corporate INN.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Corporate INN for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``businesses_inn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def businessesOgrn(self, *, prob: float = ...) -> str | None:
        """Generate a corporate OGRN.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Corporate OGRN for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``businesses_ogrn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def individualsInn(self, *, prob: float = ...) -> str | None:
        """Generate a personal INN.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Personal INN for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``individuals_inn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def individualsOgrn(self, *, prob: float = ...) -> str | None:
        """Generate a personal OGRN.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Personal OGRN for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``individuals_ogrn``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def kpp(self, *, prob: float = ...) -> str | None:
        """Generate a sample KPP.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            KPP for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``kpp``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def snils(self, *, prob: float = ...) -> str | None:
        """Generate a sample SNILS.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            SNILS for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``snils``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def middleNameFemale(self, *, prob: float = ...) -> str | None:
        """Generate a female middle name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Female middle name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``middle_name_female``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def middleNameMale(self, *, prob: float = ...) -> str | None:
        """Generate a male middle name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Male middle name for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``middle_name_male``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def orgAndVatId(
        self,
        long: bool = ...,
        dash: bool = ...,
        *,
        prob: float = ...,
    ) -> tuple[str, str] | None:
        """Generate an organization identifier and its VAT identifier.

        Parameters
        ----------
        long : bool, optional
            Use the extended representation of the identifier.
        dash : bool, optional
            Include the separator in the formatted identifier.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        tuple[str, str] or None
            Organization identifier and its corresponding VAT identifier. Return
            None when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``org_and_vat_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def orgId(
        self,
        long: bool = ...,
        dash: bool = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate an organization identifier.

        Parameters
        ----------
        long : bool, optional
            Use the extended representation of the identifier.
        dash : bool, optional
            Include the separator in the formatted identifier.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Organization identifier in the requested representation. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``org_id``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def amphoe(self, *, prob: float = ...) -> str | None:
        """Generate an amphoe.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Amphoe for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``amphoe``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def tambon(self, *, prob: float = ...) -> str | None:
        """Generate a tambon.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Tambon for the configured locale. Return None when the probability check
            skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``tambon``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyLimitedPrefix(self, *, prob: float = ...) -> str | None:
        """Generate a company limited prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company limited prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_limited_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def companyLimitedSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a company limited suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Company limited suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``company_limited_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def nonprofitPrefix(self, *, prob: float = ...) -> str | None:
        """Generate a nonprofit prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Nonprofit prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``nonprofit_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def diplomaticLicensePlate(self, *, prob: float = ...) -> str | None:
        """Generate a diplomatic license plate.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Diplomatic license plate for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``diplomatic_license_plate``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateLetterPrefix(
        self,
        region_name: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a regional plate letter prefix.

        Parameters
        ----------
        region_name : str or None, optional
            Region whose vehicle plate code should be used.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Regional plate letter prefix for the configured locale. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``plate_letter_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateLetterSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a plate letter suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Plate letter suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``plate_letter_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def plateRegionCode(
        self,
        region_name: str | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a vehicle registration region code.

        Parameters
        ----------
        region_name : str or None, optional
            Region whose vehicle plate code should be used.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Vehicle registration region code for the configured locale. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``plate_region_code``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def fullName(
        self,
        gender: Literal["M", "F", "X"] | None = ...,
        short: bool | None = ...,
        *,
        prob: float = ...,
    ) -> str | None:
        """Generate a full name.

        Parameters
        ----------
        gender : Literal['M', 'F', 'X'] or None, optional
            Gender category used to select the name.
        short : bool or None, optional
            Use the short form of the name.
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Full name for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``full_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def communeName(self, *, prob: float = ...) -> str | None:
        """Generate a localized commune name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name of a commune in the selected locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``commune_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def communePrefix(self, *, prob: float = ...) -> Any | None:
        """Generate a localized commune prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        Any or None
            Prefix used before a local commune name. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``commune_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def numberedStreet(self, *, prob: float = ...) -> str | None:
        """Generate a localized street number with at most three digits.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street number with at most three digits. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``numbered_street``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provinceName(self, *, prob: float = ...) -> str | None:
        """Generate a localized province name.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Name of a province in the selected locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``province_name``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def provincePrefix(self, *, prob: float = ...) -> str | None:
        """Generate a localized province prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Prefix used before a local province name. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``province_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subStreet(self, *, prob: float = ...) -> str | None:
        """Generate a localized sub-street address component.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Secondary street component of the generated address. Return None when
            the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sub_street``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def subStreetPrefix(self, *, prob: float = ...) -> str | None:
        """Generate a localized sub-street prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Prefix of the secondary street component. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``sub_street_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def viBuildingNumberFormat(self, *, prob: float = ...) -> str | None:
        """Select a Vietnamese building-number format.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Template used to construct a Vietnamese building number. Return None
            when the probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``vi_building_number_format``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def phonenumberPrefix(self, *, prob: float = ...) -> int | None:
        """Generate a phone number prefix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        int or None
            Phone number prefix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``phonenumber_prefix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def cityNameSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a city name suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            City name suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``city_name_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def sectionNumber(self, *, prob: float = ...) -> str | None:
        """Generate a section number.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Section number for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``section_number``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def streetNameSuffix(self, *, prob: float = ...) -> str | None:
        """Generate a street name suffix.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Street name suffix for the configured locale. Return None when the
            probability check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``street_name_suffix``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

    def minguoYear(self, *, prob: float = ...) -> str | None:
        """Generate a minguo year.

        Parameters
        ----------
        prob : float, optional
            Probability of generating a value in (0, 1]. It defaults to 0.5.

        Returns
        -------
        str or None
            Minguo year for the configured locale. Return None when the probability
            check skips generation.

        Raises
        ------
        ValueError
            If prob is outside (0, 1].

        Notes
        -----
        Faker formatter: ``minguo_year``.
        Localized formatters require a supporting locale.
        Provider reference:
        https://faker.readthedocs.io/en/master/providers.html
        """

class Fake(_ProviderMethods):
    """Wrap an independent Faker generator and its registered providers."""

    def __init__(self, backend: object) -> None:
        """Wrap an independently configured backend without changing its seed.

        Parameters
        ----------
        backend : object
            Faker-compatible provider instance created by factory infrastructure.

        Returns
        -------
        None
            The facade owns a generator for the selected locale.
        """

    @property
    def unique(self) -> UniqueFake:
        """Return the typed camelCase uniqueness view.

        Returns
        -------
        UniqueFake
            Stable view retaining the instance's unique history.
        """

    @property
    def optional(self) -> OptionalFake:
        """Return the typed camelCase optional-value view.

        Returns
        -------
        OptionalFake
            Stable view accepting a ``prob`` keyword on provider calls.
        """

    @property
    def locales(self) -> list[str]:
        """Return the configured backend locales.

        Returns
        -------
        list of str
            Detached list of configured locales.
        """

    @property
    def random(self) -> Random:
        """Return the instance's independent standard-library random generator.

        Returns
        -------
        Random
            Random generator owned by this backend instance.
        """

    def addProvider(self, provider: object) -> None:
        """Register a custom provider and invalidate cached bound methods.

        Parameters
        ----------
        provider : object
            Provider class or instance accepted by the data backend.

        Returns
        -------
        None
            New provider methods become available through camelCase lookup.
        """

    def seedInstance(self, seed: int | None = ...) -> None:
        """Reseed this generator without touching other factory instances.

        Parameters
        ----------
        seed : int or None, optional
            Deterministic integer seed or system entropy.

        Returns
        -------
        None
            The seed applies to this generator independently of other facades.
        """

    def seedLocale(self, locale: str, seed: int | None = ...) -> None:
        """Reseed a configured locale's independent generator.

        Parameters
        ----------
        locale : str
            Configured locale to reseed.
        seed : int or None, optional
            Deterministic integer seed or system entropy.

        Returns
        -------
        None
            The selected locale starts a new deterministic sequence.
        """

    def format(self, formatter: str, *args: Any, **kwargs: Any) -> Any:
        """Generate a value from a named camelCase formatter.

        Parameters
        ----------
        formatter : str
            Public provider method name.
        *args : Any
            Positional provider arguments.
        **kwargs : Any
            Provider keyword arguments, retaining snake_case names.

        Returns
        -------
        Any
            Result of calling the selected formatter with the supplied arguments.
        """

    def getFormatter(self, name: str) -> Callable[..., Any]:
        """Resolve a provider callable using its public camelCase name.

        Parameters
        ----------
        name : str
            Public provider name.

        Returns
        -------
        Callable
            Bound provider callable.
        """

    def setFormatter(self, name: str, formatter: Callable[..., Any]) -> None:
        """
        Install a formatter under its public camelCase provider name.

        Parameters
        ----------
        name : str
            Public camelCase name, with no underscores.
        formatter : Callable
            Callable accepting the desired provider arguments.

        Returns
        -------
        None
            Subsequent lookups use the registered callable.

        Raises
        ------
        ValueError
            If the name is not a public camelCase identifier.
        TypeError
            If formatter is not callable.
        """

    def __getitem__(self, locale: str) -> Fake:
        """Select a configured locale without exposing the native generator.

        Parameters
        ----------
        locale : str
            Locale already configured on this instance.

        Returns
        -------
        Fake
            This facade when its single configured locale is selected.
        """

    def __dir__(self) -> list[str]:
        """List camelCase provider methods available for the selected locale.

        Returns
        -------
        list of str
            Public facade members and callable provider aliases.
        """

    def __getattr__(self, name: str) -> Any:
        """Return a bound camelCase provider method.

        Parameters
        ----------
        name : str
            Public Orionis method name.

        Returns
        -------
        Any
            Bound callable, including dynamically registered providers.

        Raises
        ------
        AttributeError
            If the name is unknown, private, snake_case, or a raw property.
        """

class UniqueFake(_ProviderMethods):
    """Track provider results to prevent repeated values."""

    def clear(self) -> None:
        """Clear values tracked by this backend's unique view.

        Returns
        -------
        None
            The unique view starts a fresh history of generated values.
        """

    def excludeTypes(self, types: list[type]) -> UniqueFake:
        """Exclude selected result types from uniqueness checks.

        Parameters
        ----------
        types : list of type
            Result types for which repeated values are allowed.

        Returns
        -------
        UniqueFake
            View initially sharing the backend's uniqueness history. Clearing a
            view starts an independent history for that view, matching Faker.
        """

    def __getitem__(self, locale: str) -> UniqueFake:
        """Select the configured locale without exposing a native proxy.

        Parameters
        ----------
        locale : str
            Locale already configured on the backend.

        Returns
        -------
        UniqueFake
            Locale-specific uniqueness view.
        """

    def __dir__(self) -> list[str]:
        """List camelCase provider methods available for the selected locale.

        Returns
        -------
        list of str
            Public facade members and callable provider aliases.
        """

    def __getattr__(self, name: str) -> Any:
        """Return a bound camelCase provider method.

        Parameters
        ----------
        name : str
            Public Orionis method name.

        Returns
        -------
        Any
            Bound callable, including dynamically registered providers.

        Raises
        ------
        AttributeError
            If the name is unknown, private, snake_case, or a raw property.
        """

class OptionalFake(_OptionalProviderMethods):
    """Select between a generated value and None using the requested probability."""

    def __dir__(self) -> list[str]:
        """List camelCase provider methods available for the selected locale.

        Returns
        -------
        list of str
            Public facade members and callable provider aliases.
        """

    def __getattr__(self, name: str) -> Any:
        """Return a bound camelCase provider method.

        Parameters
        ----------
        name : str
            Public Orionis method name.

        Returns
        -------
        Any
            Bound callable, including dynamically registered providers.

        Raises
        ------
        AttributeError
            If the name is unknown, private, snake_case, or a raw property.
        """
