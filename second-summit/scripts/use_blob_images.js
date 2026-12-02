// Point each MongoDB profile at its Blob Storage image (re-runnable).
// Run with your Atlas ADMIN connection string, after uploading the images:
//   mongosh "<admin-connection-string>" --file scripts/use_blob_images.js
const shop = db.getSiblingDB("shop");
let changed = 0;
shop.gear_profiles.find({}, { item_id: 1 }).toArray().forEach(doc => {
  const res = shop.gear_profiles.updateOne(
    { _id: doc._id },
    { $set: { images: [`${doc.item_id}.jpg`] } }
  );
  changed += res.modifiedCount;
});
print(`Profiles updated: ${changed}`);
printjson(shop.gear_profiles.findOne({ item_id: "GEAR-001" }, { _id: 0, item_id: 1, images: 1 }));
