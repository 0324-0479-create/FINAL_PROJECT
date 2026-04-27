// ATA Real-time Password Strength Validator

const passInput = document.getElementById('register_pass_input');
const strengthMeter = document.getElementById('strength_meter_box');

if (passInput) {
    passInput.addEventListener('input', function() {
        const val = passInput.value;
        let score = 0;

        strengthMeter.className = 'strength-meter'; // Reset

        if (val === '') return; // Stop if empty

        // 1. Length Check (At least 8)
        if (val.length >= 8) score++;

        // 2. Contains a Number (Required)
        if (/\d/.test(val)) score++;

        // 3. Contains a Symbol (Required)
        if (/[\W_]/.test(val)) score++; 

        // 4. Complexity Check (Combination of letters)
        if (/[a-zA-Z]/.test(val)) score++;


        // Apply Strength Level based on score
        if (score <= 1) {
            strengthMeter.classList.add('weak');
        } else if (score === 2) {
            strengthMeter.classList.add('medium');
        } else if (score >= 3) {
            strengthMeter.classList.add('strong');
        }
    });
}

// Function to handle the Eye Toggle (for Register page)
const regEye = document.getElementById('reg_pass_eye');
if (regEye) {
    regEye.addEventListener('click', function() {
        const type = passInput.getAttribute('type') === 'password' ? 'text' : 'password';
        passInput.setAttribute('type', type);
        this.textContent = type === 'password' ? '👁' : '🙈'; // Switch icon
    });
}

// Function to handle the Eye Toggle (for Login page)
const loginEye = document.getElementById('toggle_pass_eye');
const loginPassInput = document.getElementById('password_input');
if (loginEye && loginPassInput) {
    loginEye.addEventListener('click', function() {
        const type = loginPassInput.getAttribute('type') === 'password' ? 'text' : 'password';
        loginPassInput.setAttribute('type', type);
        this.textContent = type === 'password' ? '👁' : '🙈'; // Switch icon
    });
}

