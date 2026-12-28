.pragma library

// Icon boxes and separator centre lines measured in the three Figma profiles.
var profiles = {
    56: {
        width: 384,
        icons: [[11, 8, 40], [76, 8, 40], [128, 10, 36], [176, 10, 36],
                [225, 10, 36], [272, 10, 36], [336, 8, 36]],
        dividers: [64, 320],
        tint: "#4d7599db",
        outline: "transparent",
        shadow: "#26000000",
        divider: "divider-compact.svg"
    },
    64: {
        width: 424,
        icons: [[18, 12, 40], [90, 12, 40], [146, 14, 36], [198, 14, 36],
                [250, 14, 36], [302, 14, 36], [370, 14, 36]],
        dividers: [74, 354],
        tint: "#806e7656",
        outline: "#939393",
        shadow: "#40000000",
        divider: "divider.svg"
    },
    80: {
        width: 500,
        icons: [[18, 16, 48], [98, 16, 48], [162, 16, 48], [226, 16, 48],
                [290, 16, 48], [354, 16, 48], [434, 16, 48]],
        dividers: [82, 418],
        tint: "#806e7656",
        outline: "#939393",
        shadow: "#40000000",
        divider: "divider.svg"
    }
};

var dragMinimum = 64;
var dragMaximum = 80;

function supportsHeight(height) {
    return height === 56 || (height >= dragMinimum && height <= dragMaximum);
}

function atHeight(height) {
    if (profiles[height])
        return profiles[height];

    const standard = profiles[dragMinimum];
    const large = profiles[dragMaximum];
    const progress = (height - dragMinimum) / (dragMaximum - dragMinimum);
    const interpolate = (start, end) => start + (end - start) * progress;
    return Object.assign({}, standard, {
        width: interpolate(standard.width, large.width),
        icons: standard.icons.map((box, index) =>
            box.map((value, coordinate) => interpolate(value, large.icons[index][coordinate]))),
        dividers: standard.dividers.map((value, index) => interpolate(value, large.dividers[index]))
    });
}

// The first and last slots belong to the tray. Extend only the middle,
// retaining the compact profile's deliberately unequal optical offsets.
function rowWidth(profile, count) {
    if (!Number.isInteger(count)) {
        const lower = Math.floor(count);
        const start = rowWidth(profile, lower);
        return start + (rowWidth(profile, lower + 1) - start) * (count - lower);
    }
    const boxes = profile.icons;
    const last = boxes[5];
    const pitch = (last[0] - boxes[2][0]) / 3;
    if (count > 5) return profile.width + (count - 5) * pitch;
    const edge = count ? boxes[count][0] + boxes[count][2] : boxes[1][0];
    return profile.width - (last[0] + last[2] - edge);
}

function row(profile, count, width) {
    const natural = rowWidth(profile, count);
    const boxes = profile.icons;
    const naturalSpan = natural - profile.width + profile.dividers[1] - profile.dividers[0] - 12;
    // In the narrowest supported viewport reclaim end padding before
    // compressing any hit target below 24 px. Keep both handles 12 px wide.
    const reclaim = Math.max(0, (24 * count - naturalSpan + natural - width) / 2);
    const inset = Math.min(reclaim, boxes[0][0] - 2);
    const right = width - (profile.width - profile.dividers[1]) + inset;
    const left = profile.dividers[0] - inset;
    const span = Math.max(1, right - left - 12);
    const ratio = span / Math.max(1, naturalSpan);
    const pitch = (boxes[5][0] - boxes[2][0]) / 3;
    const icons = [[boxes[0][0] - inset, boxes[0][1], boxes[0][2]]];
    for (let i = 1; i <= count; ++i) {
        const box = boxes[Math.min(i, 5)];
        const x = box[0] + Math.max(0, i - 5) * pitch;
        // Compress only when the available screen cannot fit the whole row.
        const size = Math.min(box[2], span / count);
        const center = ratio < 1 ? left + 6 + (i - 0.5) * span / count
            : left + 6 + (x + box[2] / 2 - profile.dividers[0] - 6) * ratio;
        icons.push([center - size / 2, box[1] + (box[2] - size) / 2, size]);
    }
    const bin = boxes[6];
    icons.push([width - (profile.width - bin[0]) + inset, bin[1], bin[2]]);
    return {width, icons, dividers:[left, right], inset};
}

// Split the inter-icon gaps, reserving a 12 px drag handle at each divider.
function bounds(profile, index) {
    const boxes = profile.icons;
    const last = boxes.length - 1;
    const split = i => Math.round((boxes[i][0] + boxes[i][2] + boxes[i + 1][0]) / 2);
    const left = index === 0 ? 0 : index === 1 && index !== last ? profile.dividers[0] + 6
        : index === last ? profile.dividers[1] + 6 : split(index - 1);
    const right = index === last ? profile.width : index === 0 ? profile.dividers[0] - 6
        : index === last - 1 ? profile.dividers[1] - 6 : split(index);
    return [left, right];
}

function shift(row, index, width) {
    const delta = width - row.width;
    if (index === 0) return -delta / 2;
    if (index === row.icons.length - 1) return delta / 2;
    const box = row.icons[index];
    if (!box) return 0; // Delegate leaving the model.
    return ((box[0] + box[2] / 2 - row.dividers[0]) / Math.max(1, row.dividers[1] - row.dividers[0]) - 0.5) * delta;
}
