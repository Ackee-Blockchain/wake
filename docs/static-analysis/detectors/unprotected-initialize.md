# Unprotected initialize detector

Name: `unprotected-initialize`

Reports `initialize` functions that can be called by unauthorized parties.

More precisely, public or external functions whose name starts with `initialize`, that write contract state (directly or through internal init helpers) and that are not protected in any of the following ways:

- the OpenZeppelin `initializer`, `onlyInitializing` or `reinitializer` modifiers,
- a constructor (in the contract or one of its base contracts) that calls `_disableInitializers`,
- a check of an `initialized` flag in a `require` statement or an `if` condition,
- access control based on `msg.sender`, evaluated the same way as in the `unprotected-selfdestruct` detector.

An unprotected initialize function is especially dangerous in proxy implementations and other upgradeable contracts, where the first caller becomes the owner.

## Example

```solidity linenums="1" hl_lines="9"
pragma solidity ^0.8.0;

contract VulnerableInitializeExample {
    address public owner;
    uint256 public value;
    bool private initialized;

    function initialize(address _owner, uint256 _value) external {
        owner = _owner; // (1)!
        value = _value;
    }

    function initializeGuarded(address _owner) external {
        require(!initialized, "already initialized"); // (2)!
        initialized = true;
        owner = _owner;
    }
}
```

1. The `initialize` function is not protected by any modifier, flag check or access control and so is reported.
2. The `initializeGuarded` function checks the `initialized` flag first and so is not reported.

## Parameters

The detector does not accept any additional parameters.
