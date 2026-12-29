// Pick a lucide icon for an item group from its name (fallback: Tag).
import {
  Shirt, Milk, CupSoda, Coffee, Cookie, Croissant, Apple, Carrot, Beef, Fish, Egg, IceCream, Candy, Pill,
  Baby, Sparkles, SprayCan, Smartphone, Laptop, Headphones, Watch, Gem, Footprints, Sofa, WashingMachine,
  ShoppingBag, Gift, Book, PenTool, Wrench, Lamp, Dog, Flower2, Cigarette, Wheat, Soup, Tag, Package, Glasses,
  Backpack, Plug,
} from 'lucide-vue-next'

const RULES = [
  [/shirt|tee|polo|top|kurta|shalwar|cloth|garment|apparel|dress|wear|hoodie|sweat|jacket|coat/i, Shirt],
  [/jean|pant|trouser|short|denim/i, ShoppingBag],
  [/shoe|sandal|slipper|footwear|sneaker/i, Footprints],
  [/bag|backpack|wallet/i, Backpack],
  [/watch/i, Watch], [/glass|sunglass|optic/i, Glasses], [/jewel|ring|gold|silver/i, Gem],
  [/dairy|milk|yog|cheese|butter/i, Milk], [/beverage|drink|juice|soda|water|cola/i, CupSoda],
  [/tea|coffee/i, Coffee], [/snack|chip|biscuit|cookie|namkeen/i, Cookie], [/bakery|bread|cake|rusk/i, Croissant],
  [/fruit/i, Apple], [/veg|sabzi/i, Carrot], [/meat|beef|chicken|mutton/i, Beef], [/fish|sea/i, Fish], [/egg/i, Egg],
  [/ice ?cream|frozen/i, IceCream], [/sweet|candy|choco|mithai/i, Candy], [/grocery|atta|rice|flour|grain|daal|pulse/i, Wheat],
  [/spice|masala|sauce|ketchup/i, Soup],
  [/pharma|medic|medicine|tablet|pill|health/i, Pill], [/baby|kid|toy/i, Baby],
  [/cosmetic|beauty|makeup|skin|perfume/i, Sparkles], [/house|clean|detergent|soap|wash/i, SprayCan],
  [/laundry/i, WashingMachine], [/mobile|phone/i, Smartphone], [/laptop|computer/i, Laptop],
  [/audio|headphone|earphone|speaker/i, Headphones], [/electric|charger|cable/i, Plug], [/furniture|home|decor/i, Sofa],
  [/light|lamp/i, Lamp], [/gift/i, Gift], [/book/i, Book], [/station|pen|paper/i, PenTool], [/tool|hardware/i, Wrench],
  [/pet/i, Dog], [/flower|plant/i, Flower2], [/tobacco|cigar/i, Cigarette], [/service/i, Package],
]
export function categoryIcon(name = '') {
  for (const [re, icon] of RULES) if (re.test(name)) return icon
  return Tag
}
