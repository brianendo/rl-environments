# money — changelog

## 1.2.0
- Add `Money.percent_of(bps)` for checkout fee previews and tax estimates
  (floor rounding; see README for when to use `allocate` instead).

## 1.1.0
- Add `Money.allocate(weights)` for proportional splits.
- Add `Money.__mul__(int)` for quantity math.

## 1.0.0
- Initial extraction from services/orders into a shared internal package.
