# ticket: TKT-102
# conventions: CONV-API v1.0
# Example written before the governance pack (it has no run/nonce lines).
@api @TKT-102 @endpoint:GET:/products/{id}
Feature: GET /products/{id}
  Returns a single active product by its id.

  Background:
    Given the API base URL is "https://api.shop.test/v1"
    And a product exists with id 42, name "Garden Hose" and price 24.99

  @AC-1
  Scenario: Existing product is returned
    When the client sends GET "/products/42"
    Then the response status is 200
    And the response header "Content-Type" contains "application/json"
    And the response body matches schema "Product"
    And the response field "$.price" equals 24.99

  @AC-2 @AC-3
  Scenario Outline: Invalid product ids are rejected
    When the client sends GET "/products/<id>"
    Then the response status is <status>
    And the response body matches schema "Error"
    And the response field "$.error.code" equals "<code>"

    Examples:
      | id    | status | code              |
      | 99999 | 404    | PRODUCT_NOT_FOUND |
      | abc   | 400    | MALFORMED_ID      |
