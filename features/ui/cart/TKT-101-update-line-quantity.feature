# ticket: TKT-101
# conventions: CONV-UI v1.0
# Example written before the governance pack (it has no run/nonce lines).
@ui @TKT-101 @page:cart
Feature: Cart: change the quantity of a line item
  As a shopper
  I want to change how many items of a product I buy
  So that my cart matches what I need

  Background:
    Given I am on the cart page
    And my cart contains 1 "Garden Hose" at "€ 24.99"

  @AC-1
  Scenario: Increasing the quantity updates the line total
    When I increase the quantity of "Garden Hose" to 3
    Then I should see the line total "€ 74.97" for "Garden Hose"
    And I should see "Total" showing "€ 74.97"

  @AC-2
  Scenario Outline: Quantity outside the allowed range is not accepted
    When I set the quantity of "Garden Hose" to <quantity>
    Then I should see the message "<message>"
    And I should see the quantity of "Garden Hose" as 1

    Examples:
      | quantity | message                         |
      | 0        | Quantity must be at least 1     |
      | 11       | You can order at most 10 items  |
