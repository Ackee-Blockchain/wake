// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

// Expected detections: BugPlain, BugVersioned, BugInitChain, BugInternalHelper.
// All Legit* contracts below must NOT be reported.

contract BugPlain {
    address public owner;
    uint256 public value;

    function initialize(address _owner, uint256 _value) external {
        owner = _owner;
        value = _value;
    }
}

contract BugVersioned {
    address public owner;

    function initializeV2(address _owner) public {
        owner = _owner;
    }
}

contract BugInitChain {
    address public owner;

    function initialize(address _owner) external {
        __BugInitChain_init(_owner);
    }

    function __BugInitChain_init(address _owner) internal {
        owner = _owner;
    }
}

contract BugInternalHelper {
    address public owner;

    function initialize(address _owner) external {
        setup(_owner);
    }

    function setup(address _owner) private {
        owner = _owner;
    }
}

contract LegitOzModifier {
    address public owner;
    bool private _initialized;

    modifier initializer() {
        require(!_initialized, "already initialized");
        _;
        _initialized = true;
    }

    function initialize(address _owner) external initializer {
        owner = _owner;
    }
}

contract LegitOnlyOwner {
    address public owner;

    constructor() {
        owner = msg.sender;
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "not owner");
        _;
    }

    function initialize(address _owner) external onlyOwner {
        owner = _owner;
    }
}

contract LegitRequireOwner {
    address public owner;
    address public newOwner;

    constructor() {
        owner = msg.sender;
    }

    function initialize(address _newOwner) external {
        require(msg.sender == owner, "not owner");
        newOwner = _newOwner;
    }
}

contract LegitFlagCheck {
    address public owner;
    bool private initialized;

    function initialize(address _owner) external {
        require(!initialized, "already initialized");
        initialized = true;
        owner = _owner;
    }
}

contract LegitDisabledInitializers {
    address public owner;
    uint8 private _initialized;

    constructor() {
        _disableInitializers();
    }

    function _disableInitializers() internal {
        _initialized = type(uint8).max;
    }

    function initialize(address _owner) external {
        owner = _owner;
    }
}

contract LegitNoStateWrite {
    event Initialized(address caller);

    function initialize() external {
        emit Initialized(msg.sender);
    }
}

contract LegitInternal {
    address public owner;

    function initialize(address _owner) internal {
        owner = _owner;
    }
}
