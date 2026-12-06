exports.check = async function check() {
  const success = process.env.SPIKE_RESULT === 'pass';

  return {
    success,
    message: success ? 'SpecFirewall spike passed.' : 'SpecFirewall spike blocked this merge.',
  };
};
