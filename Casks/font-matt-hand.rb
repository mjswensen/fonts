cask "font-matt-hand" do
  version "1"
  sha256 "9ab5f83f1b2f4e0e49af84bc07b1249a53c0b532ef02fe8dabdbb9a22ab18f02"

  url "https://github.com/mjswensen/fonts/releases/download/matt-hand-build-#{version}/MattHand-Variable.ttf"
  name "Matt Hand Variable"
  desc "Variable handwriting typeface"
  homepage "https://github.com/mjswensen/fonts/tree/main/matt-hand"

  font "MattHand-Variable.ttf"

  zap :not_required
end
