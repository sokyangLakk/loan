// This file is included for any additional JavaScript that needs to be loaded
// after the page has loaded completely
document.addEventListener('DOMContentLoaded', function() {
    // Add any initialization code here if needed
    console.log('Calculator initialized');
});

// Format numbers with commas
function formatNumber(number) {
    return number.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

// Format currency
function formatCurrency(amount) {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: 'USD',
        minimumFractionDigits: 2
    }).format(amount);
}