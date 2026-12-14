# ticket: TKT-103
# conventions: CONV-DB v1.0
# Example written before the governance pack (it has no run/nonce lines).
@db @TKT-103 @table:products @migration
Feature: products.price must not be negative (migration 0002)

  Background:
    Given the test database is migrated to version "0002"

  @AC-1
  Scenario Outline: Negative prices are rejected by constraint "products_price_non_negative"
    When I insert a test product with price <value>
    Then the insert is <outcome> by constraint "products_price_non_negative"
    And the test data created by this scenario is removed

    Examples:
      | value | outcome  |
      | -0.01 | rejected |
      | 0.00  | accepted |
      | 19.99 | accepted |

  @AC-2 @up
  Scenario: Migration 0002 adds constraint "products_price_non_negative"
    Given the test database is migrated to version "0001"
    When migration "0002" is applied
    Then constraint "products_price_non_negative" exists on table "products"
    And the test data created by this scenario is removed

  @AC-2 @existing-data
  Scenario: Migration 0002 fails when a test row would violate it
    Given the test database is migrated to version "0001"
    And a test product exists with price -5.00
    When migration "0002" is applied
    Then the migration fails and the schema version is still "0001"
    And the test product with price -5.00 is unchanged
    And the test data created by this scenario is removed

  @AC-3 @down
  Scenario: Down migration removes constraint "products_price_non_negative"
    When migration "0002" is rolled back
    Then constraint "products_price_non_negative" does not exist on table "products"
    And the test data created by this scenario is removed
